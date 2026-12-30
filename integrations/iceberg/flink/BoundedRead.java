import java.io.BufferedOutputStream;
import java.io.OutputStream;
import java.math.BigDecimal;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.apache.flink.api.common.JobExecutionResult;
import org.apache.flink.api.common.RuntimeExecutionMode;
import org.apache.flink.api.common.accumulators.LongCounter;
import org.apache.flink.api.common.eventtime.WatermarkStrategy;
import org.apache.flink.api.common.functions.OpenContext;
import org.apache.flink.api.common.restartstrategy.RestartStrategies;
import org.apache.flink.api.connector.source.Boundedness;
import org.apache.flink.configuration.Configuration;
import org.apache.flink.runtime.util.EnvironmentInformation;
import org.apache.flink.shaded.jackson2.com.fasterxml.jackson.databind.JsonNode;
import org.apache.flink.shaded.jackson2.com.fasterxml.jackson.databind.ObjectMapper;
import org.apache.flink.streaming.api.environment.StreamExecutionEnvironment;
import org.apache.flink.streaming.api.functions.sink.RichSinkFunction;
import org.apache.flink.table.data.RowData;
import org.apache.flink.table.runtime.typeutils.InternalTypeInfo;
import org.apache.flink.types.RowKind;

import org.apache.iceberg.IcebergBuild;
import org.apache.iceberg.Schema;
import org.apache.iceberg.Snapshot;
import org.apache.iceberg.Table;
import org.apache.iceberg.expressions.Expression;
import org.apache.iceberg.expressions.Expressions;
import org.apache.iceberg.flink.FlinkSchemaUtil;
import org.apache.iceberg.flink.TableLoader;
import org.apache.iceberg.flink.source.IcebergSource;
import org.apache.iceberg.types.Type;
import org.apache.iceberg.types.Types;

/** A local, one-task FLIP-27 job. Its sole input is a query and table identity, never expected rows. */
public final class BoundedRead {
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final String COUNT = "exported-rows";

    private static void check(boolean ok, String reason) {
        if (!ok) throw new IllegalStateException(reason);
    }

    private static String sha256(String name) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try (var input = new DigestInputStream(Files.newInputStream(Path.of(name)), digest)) {
            input.transferTo(OutputStream.nullOutputStream());
        }
        return HexFormat.of().formatHex(digest.digest());
    }

    private static Expression predicate(Schema schema, JsonNode p) {
        String column = p.get("column").asText();
        String op = p.get("op").asText();
        if (op.equals("isNull")) return Expressions.isNull(column);
        if (op.equals("notNull")) return Expressions.notNull(column);
        JsonNode v = p.get("value");
        Object value = switch (schema.findType(column).typeId()) {
            case INTEGER -> v.intValue();
            case LONG -> v.longValue();
            case STRING -> v.textValue();
            case BOOLEAN -> v.booleanValue();
            case DATE -> Math.toIntExact(LocalDate.parse(v.textValue()).toEpochDay());
            case DECIMAL -> new BigDecimal(v.textValue());
            default -> throw new IllegalArgumentException("unsupported literal type");
        };
        return switch (op) {
            case "eq" -> Expressions.equal(column, value);
            case "lt" -> Expressions.lessThan(column, value);
            case "le" -> Expressions.lessThanOrEqual(column, value);
            case "gt" -> Expressions.greaterThan(column, value);
            case "ge" -> Expressions.greaterThanOrEqual(column, value);
            default -> throw new IllegalArgumentException("unsupported predicate");
        };
    }

    private static Object value(RowData row, int pos, Type type) {
        if (row.isNullAt(pos)) return null;
        return switch (type.typeId()) {
            case INTEGER -> row.getInt(pos);
            case LONG -> row.getLong(pos);
            case STRING -> row.getString(pos).toString();
            case BOOLEAN -> row.getBoolean(pos);
            case DATE -> LocalDate.ofEpochDay(row.getInt(pos)).toString();
            case DECIMAL -> {
                Types.DecimalType decimal = (Types.DecimalType) type;
                yield row.getDecimal(pos, decimal.precision(), decimal.scale()).toBigDecimal().toPlainString();
            }
            default -> throw new IllegalArgumentException("unsupported projection type");
        };
    }

    // The sink serializes values before the connector may reuse its RowData buffer. A single
    // writer, no restarts and CREATE_NEW prevent partial attempts from being concatenated.
    private static final class Export extends RichSinkFunction<RowData> {
        private final int[] positions;
        private final Type[] types;
        private final int limit;
        private transient OutputStream stream;
        private transient LongCounter count;
        private transient long bytes;

        Export(Schema projected, JsonNode columns, int limit) {
            this.limit = limit;
            positions = new int[columns.size()];
            types = new Type[positions.length];
            for (int i = 0; i < positions.length; i++) {
                Types.NestedField field = projected.findField(columns.get(i).asText());
                positions[i] = projected.columns().indexOf(field);
                types[i] = field.type();
            }
        }

        @Override
        public void open(OpenContext context) throws Exception {
            count = getRuntimeContext().getLongCounter(COUNT);
            stream = new BufferedOutputStream(Files.newOutputStream(Path.of("rows.jsonl"),
                    StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE));
        }

        @Override
        public void invoke(RowData row, Context context) throws Exception {
            check(row.getRowKind() == RowKind.INSERT, "unexpected changelog row");
            check(count.getLocalValue() < limit, "row or cell budget exceeded");
            Object[] output = new Object[positions.length];
            for (int i = 0; i < positions.length; i++) {
                output[i] = value(row, positions[i], types[i]);
            }
            byte[] data = JSON.writeValueAsBytes(output);
            bytes += data.length + 1;
            check(bytes <= (64L << 20), "output too large");
            stream.write(data);
            stream.write('\n');
            count.add(1L);
        }

        @Override
        public void close() throws Exception {
            if (stream != null) stream.close();
        }
    }

    private static Configuration localConfig() {
        Configuration config = new Configuration();
        for (String key : List.of("jobmanager.bind-host", "jobmanager.rpc.address",
                "taskmanager.bind-host", "taskmanager.host", "rest.address", "rest.bind-address")) {
            config.setString(key, "127.0.0.1");
        }
        for (String key : List.of("rest.bind-port", "rest.port", "jobmanager.rpc.port",
                "taskmanager.rpc.port", "blob.server.port")) {
            config.setString(key, "0");
        }
        config.setString("io.tmp.dirs", System.getProperty("java.io.tmpdir"));
        config.setString("web.submit.enable", "false");
        config.setString("web.cancel.enable", "false");
        return config;
    }

    public static void main(String[] args) throws Exception {
        check(Runtime.version().feature() == 17, "use Java 17");
        JsonNode request = JSON.readTree(Path.of("request.json").toFile());
        JsonNode query = request.get("query");
        JsonNode binding = request.get("binding");
        long id = query.get("snapshotId").longValue();
        org.apache.hadoop.conf.Configuration local = new org.apache.hadoop.conf.Configuration(false);
        local.set("fs.defaultFS", "file:///");
        local.set("fs.file.impl", "org.apache.hadoop.fs.RawLocalFileSystem");
        try (TableLoader loader = TableLoader.fromHadoopTable(request.get("metadata").textValue(), local)) {
            loader.open();
            Table table = loader.loadTable();
            Snapshot snapshot = table.snapshot(id);
            check(table.uuid().toString().equals(binding.get("tableUuid").textValue()) && snapshot != null
                    && id == binding.get("snapshotId").longValue()
                    && snapshot.sequenceNumber() == request.get("sequence").longValue()
                    && snapshot.manifestListLocation().equals(request.get("manifestList").textValue()),
                    "table or snapshot identity mismatch");

            Schema schema = table.schema();
            for (JsonNode c : request.get("fields")) {
                Types.NestedField f = schema.findField(c.get("name").textValue());
                check(f != null && f.fieldId() == c.get("id").intValue()
                        && f.isRequired() == c.get("required").booleanValue()
                        && f.type().toString().replace(" ", "").equals(c.get("type").asText().replace(" ", "")),
                        "field ID, type or requiredness mismatch");
            }
            Set<String> names = new HashSet<>();
            for (JsonNode name : query.get("columns")) names.add(name.asText());
            List<Expression> filters = new ArrayList<>();
            for (JsonNode p : query.get("predicates")) {
                names.add(p.get("column").asText());
                filters.add(predicate(schema, p));
            }
            // The connector evaluates row filters in projected schema order. Only the sink
            // drops filter-only columns and restores the requested output column order.
            Schema projected = schema.select(names);
            IcebergSource<RowData> source = IcebergSource.forRowData()
                    .tableLoader(loader).table(table).streaming(false).useSnapshotId(id)
                    .caseSensitive(true).project(projected).filters(filters).exposeLocality(false).build();
            check(source.getBoundedness() == Boundedness.BOUNDED, "unbounded source");
            StreamExecutionEnvironment env = StreamExecutionEnvironment.createLocalEnvironment(1, localConfig());
            env.setRuntimeMode(RuntimeExecutionMode.BATCH);
            env.setRestartStrategy(RestartStrategies.noRestart());
            env.fromSource(source, WatermarkStrategy.noWatermarks(), "Iceberg snapshot",
                    InternalTypeInfo.of(FlinkSchemaUtil.convert(projected))).setParallelism(1)
                    .addSink(new Export(projected, query.get("columns"), request.get("limit").intValue()))
                    .name("Projected rows").setParallelism(1);
            JobExecutionResult result = env.execute("Read immutable Iceberg snapshot");
            Long rows = result.getAccumulatorResult(COUNT);
            check(rows != null, "missing completed sink count");
            Map<String, Object> receipt = Map.of(
                    "flink", EnvironmentInformation.getVersion(), "iceberg", IcebergBuild.version(),
                    "jobId", result.getJobID().toString(), "snapshotId", snapshot.snapshotId(),
                    "tableUuid", table.uuid().toString(), "rows", rows,
                    "requestSha256", sha256("request.json"), "rowsSha256", sha256("rows.jsonl"));
            Files.write(Path.of("completed.json"), JSON.writeValueAsBytes(receipt), StandardOpenOption.CREATE_NEW);
        }
    }
}
