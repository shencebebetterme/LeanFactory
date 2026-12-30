"""ROS 2 packet and reading literals, including the complete CDR words."""
from copy import deepcopy


def _vec(values):
    x, y, z = values
    return dict(x=x, y=y, z=z)


def _packet(p):
    data = bytes.fromhex(p["cdr"])
    if len(data) % 4:
        raise ValueError("partial ROSBag CDR word")
    words = [int.from_bytes(data[i:i+4], "little") for i in range(0, len(data), 4)]
    return dict(row=p["row"], received=p["received"], stamp=p["stamp"],
                sensor=list(p["sensor"].encode("ascii")), kind=p["kind"], xyz=_vec(p["xyz"]), cdr=words)


def project(doc):
    if doc["schema"] != "rosbag-tf-v1":
        raise ValueError("unknown ROSBag record")
    return dict(source=[_packet(p) for p in doc["source"]], replay=[_packet(p) for p in doc["replay"]],
                readings=[dict(point=r["point"], calibration=r["calibration"], xyz=_vec(r["xyz"]))
                          for r in doc["readings"]])


def reconstruct(value):
    result = deepcopy(value)
    for stream in ("source", "replay"):
        for p in result[stream]:
            if p["kind"] not in ("point", "shift", "half"):
                raise ValueError("unexpected ROSBag packet")
            p["kind"] = (p["kind"],)
    return result
