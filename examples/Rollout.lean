import RolloutRecords

/-!
The two runs share a layer-0 gate/up release sequence. They run different
workloads. No token ID or hidden state is assumed equal across the two runs.
-/
namespace Rollout
open KVCache
set_option maxRecDepth 64000
set_option maxHeartbeats 20000000

def release (f : WeightSync.Frame) : Release :=
  ⟨f.version, f.gate.flatten, f.up.flatten⟩

def resident (s : WeightSync.Shape) (f : WeightSync.Frame) : Release :=
  ⟨f.version, (WeightSync.rebuild s f .gate).flatten, (WeightSync.rebuild s f .up).flatten⟩

/-- Each consumer release is the concatenation of both sets of local shards,
    in rank order. Acknowledgements alone cannot establish this equality. -/
theorem installed {w : WeightSync.Trace} {c : Trace} (hw : WeightSync.Valid w)
    (linked : c.releases = w.frames.map release) :
    c.releases = w.frames.map (resident w.shape) := by
  rw [linked]
  apply List.map_congr_left
  intro f hf
  have rows := (hw.releases f hf).exactSource
  simp only [resident, rows, WeightSync.Frame.source, release]

/-- Equal row-major words only fix a matrix once both dimensions agree. -/
theorem rows {x y : List (List Nat)} {width : Nat} (len : x.length = y.length)
    (hx : ∀ r ∈ x, r.length = width) (hy : ∀ r ∈ y, r.length = width)
    (words : x.flatten = y.flatten) : x = y := by
  induction x generalizing y with
  | nil => simpa using len.symm
  | cons r rs ih =>
    cases y with
    | nil => simp at len
    | cons s ss =>
      obtain ⟨hd, tl⟩ := List.append_inj (show r ++ rs.flatten = s ++ ss.flatten from words)
        ((hx r (by simp)).trans (hy s (by simp)).symm)
      have rest := ih (by simpa using len)
        (fun x h => hx x (by simp [h])) (fun y h => hy y (by simp [h])) tl
      rw [hd, rest]

/-- Coalesce only consecutive identical reads of both matrices with one version tag.
    A load with no following forward contributes nothing. -/
def consumed (c : Trace) := (c.frames.map Frame.release).eraseReps

def Handoff (w : WeightSync.Trace) (c : Trace) : Prop :=
  c.layout.projectionRows = w.shape.height ∧ c.layout.projectionCols = w.shape.width ∧
  c.releases = w.frames.map release ∧ consumed c = w.frames.map release

instance (w : WeightSync.Trace) (c : Trace) : Decidable (Handoff w c) := by
  unfold Handoff
  infer_instance

/-- For every recorded forward, the observed 2D matrices agree with both
    the trainer's source and the reconstructed local shards. -/
theorem forward {w : WeightSync.Trace} {c : Trace} (hw : WeightSync.Valid w)
    (hc : Valid c) (link : Handoff w c) {pre post : List Event} {f : Frame}
    (cut : c.events = pre ++ .run f :: post) :
    ∃ s ∈ w.frames, s.version = f.view.version ∧ s.gate = f.gate ∧ s.up = f.up ∧
      resident w.shape s = f.release := by
  have seen := hc.forward cut
  rw [link.2.2.1] at seen
  obtain ⟨s, hs, eq⟩ := List.mem_map.mp seen
  have good := hw.releases s hs
  have sized := hc.measured cut
  have same {a b} (ha : WeightSync.WellSized w.shape a) (hb : c.layout.Sized b)
      (matchWords : a.flatten = b.flatten) : a = b :=
    rows (width := w.shape.width) (ha.1.trans (hb.1.trans link.1).symm)
      (fun row h => (ha.2 row h).1) (fun row h => (hb.2 row h).trans link.2.1) matchWords
  refine ⟨s, hs, congrArg Release.version eq, same good.gate sized.1 (congrArg Release.gate eq),
    same good.up sized.2.1 (congrArg Release.up eq), ?_⟩
  exact (show resident w.shape s = release s by
    simp only [resident, good.exactSource, WeightSync.Frame.source, release]).trans eq

/-- Every reuse has an earlier writer under the same adapter and release.
    The matching source matrices were observed at the consuming forward. -/
theorem reuse {w : WeightSync.Trace} {c : Trace}
    (hw : WeightSync.Valid w) (hc : Valid c) (link : Handoff w c)
    {pre post : List Event} {f : Frame} {k : Nat} {b : Lease}
    (cut : c.events = pre ++ .run f :: post)
    (slot : f.view.table[k]? = some b) (old : k * c.layout.page < f.past) :
    ∃ g, Event.run g ∈ pre ∧ g.view.adapter = f.view.adapter ∧
      (∃ q ∈ g.written c.layout, q.content = f.view.slice c.layout k f.past) ∧
      ∃ s ∈ w.frames, s.version = f.view.version ∧ s.version = g.view.version ∧
        s.gate = f.gate ∧ s.up = f.up ∧ resident w.shape s = f.release := by
  obtain ⟨g, hg, hv, ha, pages⟩ := hc.writer cut slot old
  obtain ⟨s, hs, tag, rest⟩ := forward hw hc link cut
  exact ⟨g, hg, ha, pages, s, hs, tag, tag.trans hv.symm, rest⟩

abbrev training := WeightsGood.Replay.sample
abbrev cache := PagesGood.Replay.sample
abbrev stale := PagesStale.Replay.sample

theorem bound : Handoff training cache := by decide +kernel

theorem fromWorkers :
    cache.releases = training.frames.map (resident training.shape) ∧
    consumed cache = training.frames.map (resident training.shape) := by
  have installedAll := installed WeightsGood.Replay.result bound.2.2.1
  exact ⟨installedAll, bound.2.2.2.trans (bound.2.2.1.symm.trans installedAll)⟩

/-- A real forward reads a stale word even after the cache has been reset.
    It is rejected against the original directory despite identical logits. -/
theorem staleRead :
    stale.releases = cache.releases ∧
    stale.frames.map Frame.logits = cache.frames.map Frame.logits ∧
    consumed stale ≠ consumed cache ∧ ¬ Valid stale :=
  ⟨by decide +kernel, by decide +kernel, by decide +kernel, PagesStale.Replay.refuted⟩

/-- Change the declared v8 up[4,1] to match the stale forward. This local
    record now passes, including the two forward matrices, but disagrees with
    the correct training run. Only the manifest is edited here. -/
def wrongManifest : Trace :=
  { stale with releases := stale.releases.modify 1 fun r =>
      { r with up := r.up.modify 17 (fun _ => 16072) } }

theorem locallyAccepted : Valid wrongManifest :=
  KVCache.sound (by decide +kernel)

theorem versionLabels : wrongManifest.versions = cache.versions := by decide +kernel

theorem differentRelease :
    wrongManifest.releases ≠ training.frames.map (resident training.shape) ∧
    ¬ Handoff training wrongManifest := by decide +kernel

/-- Both independent fault recordings have the very same wrong word. -/
theorem staleMatch :
    wrongManifest.releases =
      WeightsFault.Replay.sample.frames.map (resident WeightsFault.Replay.sample.shape) ∧
    consumed stale = wrongManifest.releases := by decide +kernel

theorem sourceUnchanged :
    WeightsFault.Replay.sample.frames.map release = training.frames.map release := by decide +kernel

/-- A cache run can have the correct weights and still violate the lease policy,
    with no changes to any recorded output logit. -/
theorem sameLogits :
    Handoff training PagesFault.Replay.sample ∧
    PagesFault.Replay.sample.frames.map Frame.logits = cache.frames.map Frame.logits ∧
    ¬ Valid PagesFault.Replay.sample :=
  ⟨by decide +kernel, by decide +kernel, PagesFault.Replay.refuted⟩

/-- The trace ends after loading 8 but before the next request. The local
    cache remains valid. Comparing catalogs alone cannot detect this cut. -/
def abandoned : Trace := { cache with events := cache.events.take 7 }

theorem noForward :
    Valid abandoned ∧ abandoned.releases = cache.releases ∧
    (abandoned.before abandoned.events).version = 8 ∧
    (consumed abandoned).map Release.version = [7] ∧ ¬ Handoff training abandoned :=
  ⟨KVCache.sound (by decide +kernel), rfl, by decide +kernel, by decide +kernel, by decide +kernel⟩

theorem sharedPrefix :
    ∃ g, Event.run g ∈ cache.events.take 2 ∧ g.view.version = 7 ∧
      ∃ source ∈ training.frames, source.version = g.view.version ∧
        resident training.shape source = g.release := by
  let f := cache.frames[1]'(by decide +kernel)
  obtain ⟨g, hg, _, _, _, _, current, original, _⟩ :=
    reuse WeightsGood.Replay.result PagesGood.Replay.result bound
      (pre := cache.events.take 2) (post := cache.events.drop 3) (f := f)
      (k := 0) (b := ⟨7, 1⟩) (by rfl) (by rfl) (by decide +kernel)
  have tag : g.view.version = 7 := original.symm.trans current
  obtain ⟨before, after, eq⟩ := List.mem_iff_append.mp (List.mem_of_mem_take hg)
  obtain ⟨s, hs, ver, _, _, data⟩ := forward WeightsGood.Replay.result PagesGood.Replay.result bound eq
  exact ⟨g, hg, tag, s, hs, ver, data⟩

theorem versionEight :
    let f := cache.frames[2]'(by decide +kernel)
    f.view.version = 8 ∧ f.past = 0 ∧
      ∃ s ∈ training.frames, s.version = 8 ∧ s.gate = f.gate ∧ s.up = f.up ∧
        resident training.shape s = f.release := by
  let f := cache.frames[2]'(by decide +kernel)
  have hit := forward WeightsGood.Replay.result PagesGood.Replay.result bound
    (pre := cache.events.take 7) (post := cache.events.drop 8) (f := f) rfl
  exact ⟨rfl, PagesGood.Replay.result.cold_after_load (version := 8)
    (pre := cache.events.take 6) (post := cache.events.drop 8) (f := f) rfl, hit⟩

end Rollout
