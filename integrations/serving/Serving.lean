import Fleet
import Prefix

/-!
Compare two independent executions against the same delivered weights.
Device page IDs and scheduler block IDs are local to each allocator. We
join hits on their logical index, original writer and complete prefix.
-/
namespace Serving

open WeightSync.Release
open V1Prefix (Step Cell)

def slot (u : KVCache.Launch) : V1Prefix.Slot :=
  ⟨u.request, u.version, u.tokens, u.past⟩

abbrev Shared (page j : Nat) (writer reader : KVCache.Launch) (e : Cell)
    (lease : KVCache.Lease) :=
  writer.request = e.writer ∧ writer.version = e.version ∧ reader.version = writer.version ∧
  writer.past ≤ j * page ∧ (j + 1) * page ≤ writer.tokens.length ∧
  (j + 1) * page ≤ reader.past ∧
  writer.tokens.take ((j + 1) * page) = e.context ∧
  reader.tokens.take ((j + 1) * page) = e.context ∧
  writer.table[j]? = some lease ∧ reader.table[j]? = some lease

abbrev Same (a : KVCache.Audit) (s : Step) (i : Nat) (u : KVCache.Launch) :=
  a.launches[i]? = some u ∧ s.launch.slot = slot u ∧ u.adapter = 0 ∧
  s.call.scheduled = Fleet.fresh u ∧ u.past = s.hits.length * a.geometry.page ∧
  ∀ hit ∈ s.hits.zipIdx, ∃ p ∈ a.launches.zipIdx, p.2 < i ∧
    ∃ lease ∈ u.table, Shared a.geometry.page hit.2 p.1 u hit.1 lease

abbrev Aligned (o : Fleet.Order) (v : V1Prefix.Audit) (a : KVCache.Audit) :=
  o.model = v.profile.model ∧ v.profile.blockSize = a.geometry.page ∧
  v.steps.length = a.launches.length ∧
  ∀ item ∈ v.steps.zipIdx, ∃ u ∈ a.launches, Same a item.1 item.2 u

structure Certified (o : Fleet.Order) (q : V1Prefix.Order) (m : Nat) (t : Trace) (c : List Commitment)
    (v : V1Prefix.Audit) (a : KVCache.Audit) (b : KVCache.Bindings) : Prop where
  device : Fleet.Ready o m t c a b
  schedule : V1Prefix.Ready q m t c v
  align : Aligned o v a

variable {o : Fleet.Order} {q : V1Prefix.Order} {m : Nat} {t : Trace} {c : List Commitment}
  {v : V1Prefix.Audit} {a : KVCache.Audit} {b : KVCache.Bindings}

theorem Certified.launch (h : Certified o q m t c v a b)
    {i : Nat} {s : Step} (seen : v.steps[i]? = some s) :
    ∃ u ∈ a.launches, Same a s i u :=
  h.align.2.2.2 (s, i) (List.mem_zipIdx_iff_getElem?.mpr seen)

abbrev Contribution (a : KVCache.Audit) (b : KVCache.Bindings) (t : Trace)
    (c : List Commitment) (s : Step) (i j : Nat) (e : Cell) :=
    ∃ (k : Nat) (w r : KVCache.Launch) (lease : KVCache.Lease)
        (fw fr : KVCache.Forward),
      k < i ∧ a.launches[k]? = some w ∧ a.launches[i]? = some r ∧
      Shared a.geometry.page j w r e lease ∧
      b.forwards[k]? = some fw ∧ b.forwards[i]? = some fr ∧
      fw.request = e.writer ∧ fr.request = s.call.request ∧
      fw.version = fr.version ∧ fr.version = e.version ∧ fw.layers = fr.layers ∧
      ∀ l ∈ fr.layers, Fleet.measured (e.version, l) ∈ c ∧
        (e.version, l.layer, l.shards) ∈ Fleet.received t

/-- For every reused scheduler block the corresponding physical page has
the same earlier writer, position and lease generation. Both forwards
used identical layers, each committed by the trainer and all TP workers. -/
theorem Certified.page (h : Certified o q m t c v a b)
    {i j : Nat} {s : Step} {e : Cell}
    (seen : v.steps[i]? = some s) (hit : s.hits[j]? = some e) :
    Contribution a b t c s i j e := by
  obtain ⟨r, _, atR, same, _, _, _, origin⟩ := h.launch seen
  obtain ⟨⟨w, k⟩, prior, earlier, lease, _, link⟩ :=
    origin (e, j) (List.mem_zipIdx_iff_getElem?.mpr hit)
  have atW : a.launches[k]? = some w := List.mem_zipIdx_iff_getElem?.mp prior
  obtain ⟨fw, fW, reqW, tagW, _⟩ := h.device.forward atW
  obtain ⟨fr, fR, reqR, tagR, bound⟩ := h.device.forward atR
  have writer : w.request = e.writer := link.1
  have eq : r.version = w.version := link.2.2.1
  have both : fw.version = fr.version := tagW.trans (eq.symm.trans tagR.symm)
  have vre : r.version = e.version := eq.trans link.2.1
  have rq : s.call.request = r.request := congrArg V1Prefix.Slot.request same
  have layers := h.device.serving.same_version
    (List.mem_iff_getElem?.mpr ⟨_, fW⟩) (List.mem_iff_getElem?.mpr ⟨_, fR⟩) both
  rw [vre] at bound
  exact ⟨k, w, r, lease, fw, fr, earlier, atW, atR, link, fW, fR,
    reqW.trans writer, reqR.trans rq.symm, both, tagR.trans vre, layers, bound⟩

/-- Begin at the actual scheduler block ID. A producer in scheduler
history and a physical writer on the other run agree in logical position. -/
theorem Certified.observed (h : Certified o q m t c v a b)
    {pre post : List Step} {s : Step} {j id : Nat}
    (cut : v.steps = pre ++ s :: post) (used : s.call.hit[j]? = some id) :
    ∃ e, s.hits[j]? = some e ∧ e.block = id ∧ V1Prefix.Produced pre e ∧
      e.version = s.launch.version ∧ e.salt = s.call.salt ∧
      Contribution a b t c s pre.length j e := by
  obtain ⟨e, got, eq, producer, _, tag, salt, _⟩ := h.schedule.hit cut used
  have seen : v.steps[pre.length]? = some s := by simp [cut]
  exact ⟨e, got, eq, producer, tag, salt, h.page seen got⟩

end Serving
