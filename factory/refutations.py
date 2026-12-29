"""Kernel counterexamples to the generated conclusions.

Each proof is checked against the compiled result with exactly the same data
substitution as the one in the witness. Universal claims get concrete
instantiations. The domain assumptions of that instance must still hold.
"""

RESULT_PROOFS = {
    "lean-collectives": """intro h
  have slot := (h.2.2.2.2.2 0 (by decide +kernel) 0 (by decide +kernel)).2
  have s : Collectives.Sums (changed.eventsAt 0) 0 [-153] := slot.2.2.2.2.2.2
  obtain ⟨vs, ins, out⟩ := s 0 (by decide)
  have orig := (Replay.semantics.2.2.2.2.2 0 (by decide +kernel) 0 (by decide +kernel)).2
  have z : Collectives.Sums (Replay.capture.eventsAt 0) 0 [-154] := orig.2.2.2.2.2.2
  obtain ⟨ws, ins', out'⟩ := z 0 (by decide)
  have eq : vs = ws := (List.map_inj_right (f := some) (fun _ _ eq => Option.some.inj eq)).mp (ins.symm.trans ins')
  subst ws
  exact absurd (out.trans out'.symm) (by decide +kernel)""",
    "lean-parquet": "decide +kernel",
    "lean-reorg": """intro h
  obtain ⟨past, first, fill, tail, e, _, _, complete, _⟩ := h.2.1
  let misses : List Reorg.Action → Bool := fun
    | .rollback f :: .scan xs :: _ =>
      decide (xs ≠ Reorg.rebuild (blocks.dropWhile fun b => b.height < f))
    | _ => true
  have none : ∀ i : Fin changed.length, misses (changed.drop i.val) = true := by decide +kernel
  have atCut := none ⟨past.length, by rw [e]; simp⟩
  change misses (changed.drop past.length) = true at atCut
  rw [e, List.drop_left] at atCut
  exact of_decide_eq_true atCut complete""",
    "lean-resharding": """intro h
  -- One admissible total arithmetic, zero gradient, and parameter "right".
  let ar : Reshard.Optimizer.Arithmetic :=
    ⟨id, id, id, 1, (· + ·), (· - ·), (· * ·), (· / ·), Nat.sqrt, (· ^ ·)⟩
  have e := congrFun (h ar (fun (_ : Unit) _ _ _ => 0) ()) [114, 105, 103, 104, 116]
  have cell := congrArg (fun p => (p.bind (·.cells[0]?)).map (·.second)) e
  exact absurd cell (by decide +kernel)""",
    "lean-seq-packing": """intro h
  have eq := (h (xs := changed.ranks[0].values) (Or.inr ⟨_, List.getElem_mem (l := changed.ranks) (n := 0) (by decide), rfl⟩)
    (k := 17) (by decide)).2
  exact absurd eq (by decide +kernel)""",
    "lean-erc-vaults": "decide +kernel",
    "lean-moe-routing": "decide +kernel",
    "lean-stablehlo": """intro h
  have eq := (h 1 1 1 0 0 (by decide) (by decide) (by decide) (by decide) (by decide)).1
  exact absurd eq (by decide +kernel)""",
    "lean-lora": """intro h
  exact absurd h.1 (by decide +kernel)""",
    "lean-wallet-calls": """intro h
  have floor := h.1.2.2.2.2.2.2 changed.transactions[0] (List.getElem_mem _)
  exact absurd floor (by decide +kernel)""",
    "lean-erc7683": """intro h
  obtain ⟨q, accepted, _⟩ := h changed.events [] (List.append_nil _).symm
  have bad : Intents.run changed.order .funded changed.events = none := by decide +kernel
  rw [bad] at accepted
  contradiction""",
    "lean-ai-labs": """intro h
  exact refuted ((MiniAutodiff.Capture.check_iff _).mpr h)""",
    "lean-apache-arrow": """intro h
  exact different ((h _).mp ((ArrowKeyedCase.uniqueTake _).mpr rfl)).symm""",
    "lean-safetensors": """intro h
  -- A short admissible witness with the recorded peak and four half-peaks.
  -- Real complete rows are checked separately.
  let words := [16028, 15900, 15900, 15900, 15900]
  have e := (h changed[0] (List.getElem_mem _) words (by decide +kernel) (by decide +kernel)).1
  exact absurd e (by decide +kernel)""",
    "lean-dlpack": """intro h
  have e := (h [0,0] (by decide +kernel)).2.2.2.2.1
  exact absurd e (by decide +kernel)""",
    "lean-mxfp4-convert": """intro h
  -- One nonzero subnormal at lane 3. Reduce reads before evaluating the dot.
  let x : ModelConversion.Activation CheckedPair.dims.cols :=
    ⟨ModelConversion.Buffer.build fun i => if i.val = 6 then 1 else 0⟩
  have finite : x.invalid = none := by
    apply x.valid_iff.mpr
    intro i
    simp only [x, ModelConversion.Activation.atByte, ModelConversion.Buffer.get_build]
    split <;> split <;> decide +kernel
  have e := (h x finite).2.1 (0,0)
  simp only [ModelConversion.Target.affineBF16, ModelConversion.Source.affineBF16,
    ModelConversion.dot, ModelConversion.Target.weights, ModelConversion.Source.weights,
    ModelConversion.Target.payload, ModelConversion.Source.payload,
    ModelConversion.Target.scale, ModelConversion.Source.scale,
    ModelConversion.Target.offset, ModelConversion.Source.offset,
    x, ModelConversion.Activation.ticks, ModelConversion.Activation.atByte,
    ModelConversion.Literal.source, ModelConversion.Literal.target, ModelConversion.Layout.read,
    ModelConversion.Buffer.get_build] at e
  exact absurd e (by decide +kernel)""",
    "lean-microscaling": """intro h
  obtain ⟨_, xs, _, wire, prefixes, _⟩ := h
  have inj : ∀ x y : MX.GGML.Observation, x.serialize = y.serialize → x = y := by
    rintro ⟨a, v⟩ ⟨b, w⟩ eq
    have bytes := congrArg (fun p => p.mx ++ p.q8) eq
    have words := congrArg MX.GGML.Packet.word eq
    simp only [MX.GGML.Observation.serialize, List.take_append_drop] at bytes
    have e : a.record = b.record := by
      funext i
      have eq := congrArg (fun xs => xs[i.val]?) bytes
      simp only [List.getElem?_ofFn, dite_eq_left i.isLt, Option.some.injEq] at eq
      exact Fin.ext eq
    have p : a = b := Option.some.inj ((MX.GGML.parse_record a).symm.trans
      ((congrArg MX.GGML.parse? e).trans (MX.GGML.parse_record b)))
    have vw : v = w := Fin.ext words
    rw [p, vw]
  let obs := (changed.blocks.mapM MX.GGML.Packet.decode).get (by decide +kernel)
  have e : obs.map MX.GGML.Observation.serialize = changed.blocks :=
    MX.GGML.decoded_exact (Option.some_get _).symm
  have eq : xs = obs := (List.map_inj_right inj).mp (wire.trans e.symm)
  rw [eq] at prefixes
  obtain ⟨z, ok, word, _⟩ := prefixes [obs[0]] obs[1] (obs.drop 2) rfl
  have wrong := congrArg (fun r => r.toOption.map fun s => s.total.word) ok
  simp only [Except.toOption, Option.map_some, word] at wrong
  exact absurd wrong (by decide +kernel)""",
    "lean-quantization": """intro h
  have e := (h (i := 0) (x := changed.inputs[0]) rfl).2.2.1
  exact absurd e (by decide +kernel)""",
    "lean-quant-audit": """intro h
  obtain ⟨t, ht, _, _, every⟩ := h 0 ProjectionEvidence.original.sites[0] rfl
  have fixed : t = ProjectionEvidence.repaired.sites[0] := Option.some.inj ht.symm
  subst t
  have eq := every 0 [255,0,255,0] rfl 0 (by decide +kernel) _ _ (List.Perm.refl _) (List.Perm.refl _)
  exact absurd eq (by decide +kernel)""",
    "lean-agent-payments": """intro h
  exact absurd h.2.2.1 (by decide +kernel)""",
    "lean-eth-requests": """intro h
  obtain ⟨p, fits, _, wire, _⟩ := h.2
  exact refuted ((Prague.Electra.accepted_payload _).mpr ⟨p, fits, wire⟩)""",
    "lean-crypto-tactics": """intro h
  exact absurd (h Nat id 0 (by decide)) (by decide +kernel)""",
    "lean-ml-dsa-codec": "decide +kernel",
    "lean-ml-kem-ntt": """intro h
  let rest : MlKem.Object.Encoder.Region := fun _ => 0
  exact different (Option.some.inj ((h rest).1.symm.trans (Recorded.result rest).1))""",
}
