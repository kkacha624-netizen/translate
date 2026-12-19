import Lean

abbrev Row := Bool × String × String

def safe (s : String) : Bool :=
  s.toList.any (fun c => ('ぁ' ≤ c && c ≤ 'ヿ') || ('一' ≤ c && c ≤ '鿿')) &&
  s.toList.all (fun c => c.toNat ≥ 32 && !"\\{}$&#%_^~".toList.contains c)

def Allowed (r : Row) (y : String) : Prop :=
  (r.1 = true ∧ safe r.2.2 = true ∧ y = r.2.2) ∨
  ((r.1 = false ∨ safe r.2.2 = false) ∧ y = r.2.1)

def Spec : List Row → List String → Prop
  | [], [] => True
  | r :: rs, y :: ys => Allowed r y ∧ Spec rs ys
  | _, _ => False

def choose (r : Row) : String :=
  if r.1 && safe r.2.2 then r.2.2 else r.2.1

def render (rs : List Row) := rs.map choose

def verify : List Row → List String → Bool
  | [], [] => true
  | r :: rs, y :: ys => (y == choose r) && verify rs ys
  | _, _ => false

theorem choice (r : Row) (y : String) : y = choose r ↔ Allowed r y := by
  cases h : r.1 <;> cases k : safe r.2.2 <;> simp [Allowed, choose, h, k]

theorem implementation (rs : List Row) : Spec rs (render rs) := by
  induction rs with
  | nil => trivial
  | cons r rs ih => exact ⟨(choice r _).mp rfl, ih⟩

theorem verifier (rs : List Row) (ys : List String) :
    verify rs ys = true ↔ Spec rs ys := by
  induction rs generalizing ys with
  | nil => cases ys <;> simp [verify, Spec]
  | cons r rs ih => cases ys <;> simp [verify, Spec, choice, ih]

theorem fixed_preserved (s proposal : String) :
    choose (false, s, proposal) = s := by simp [choose]

theorem accepted_unique (rs : List Row) (ys : List String) :
    verify rs ys = true ↔ ys = render rs := by
  induction rs generalizing ys with
  | nil => cases ys <;> simp [verify, render]
  | cons r rs ih =>
    cases ys <;> simp [verify, ih, render]

abbrev Request := Row × Option String

def resolve (q : Request) : Row :=
  match q.2 with
  | some term => (q.1.1, q.1.2.1, term)
  | none => q.1

def valid (q : Request) : Bool := q.2.all safe

def accepts (qs : List Request) (ys : List String) :=
  qs.all valid && verify (qs.map resolve) ys

theorem glossary_verifier (qs : List Request) (ys : List String) :
    accepts qs ys = true ↔ (∀ q ∈ qs, valid q = true) ∧ Spec (qs.map resolve) ys := by
  simp [accepts, verifier]

theorem glossary_priority (s guess term : String) (h : safe term = true) :
    choose (resolve ((true, s, guess), some term)) = term := by
  simp [resolve, choose, h]

theorem protected_priority (s guess : String) (term : Option String) :
    choose (resolve ((false, s, guess), term)) = s := by
  cases term <;> simp [resolve, choose]

def publish (pdf refs glyphs japanese : Bool) := pdf && refs && glyphs && japanese

theorem publish_spec (p r g j : Bool) :
    publish p r g j = true ↔ p = true ∧ r = true ∧ g = true ∧ j = true := by
  simp [publish, and_assoc]

abbrev Context := List Request × List Nat × List String

def clean (s : String) : Bool :=
  s.toList.all (fun c => c.toNat ≥ 32 && !"\\{}$&#%_^~".toList.contains c)

def ContextSpec (c : Context) : Prop :=
  c.2.1 = List.range c.1.length ∧
  c.2.2.length = c.1.length + 1 ∧
  (∀ q ∈ c.1, valid q = true) ∧
  (∀ s ∈ c.2.2, clean s = true) ∧
  safe (String.join c.2.2) = true

def gate (c : Context) : Bool :=
  c.2.1 == List.range c.1.length &&
  c.2.2.length == c.1.length + 1 &&
  c.1.all valid && c.2.2.all clean && safe (String.join c.2.2)

theorem gate_spec (c : Context) : gate c = true ↔ ContextSpec c := by
  simp [gate, ContextSpec, and_assoc]

def weave : List String → List String → List (Bool × String)
  | a :: rest, s :: tail => (false,s) :: (true,a) :: weave rest tail
  | _, ss => ss.map fun s => (false,s)

theorem protected_order (as' ss : List String) (h : ss.length = as'.length + 1) :
    ((weave as' ss).filter Prod.fst).map Prod.snd = as' := by
  induction as' generalizing ss with
  | nil =>
    cases ss with
    | nil => simp at h
    | cons s tail =>
      have ht : tail = [] := by simpa using h
      simp [ht, weave]
  | cons a rest ih =>
    cases ss with
    | nil => simp at h
    | cons s tail =>
      have ht : tail.length = rest.length + 1 := by simpa using h
      simp [weave, ih tail ht]

def restore (c : Context) : Option String :=
  if gate c then
    some (String.join ((weave (render (c.1.map resolve)) c.2.2).map Prod.snd))
  else none

theorem restore_spec (c : Context) : (restore c).isSome = true ↔ ContextSpec c := by
  unfold restore
  split <;> simp_all [gate_spec]

theorem accepted_context_order (c : Context) (h : (restore c).isSome = true) :
    ((weave (render (c.1.map resolve)) c.2.2).filter Prod.fst).map Prod.snd =
      render (c.1.map resolve) := by
  apply protected_order
  simpa [render] using ((restore_spec c).mp h).2.1

abbrev Hits := List (Bool × Bool)

def tally : Hits → Nat × Nat × Nat
  | [] => (0,0,0)
  | (a,b) :: rest =>
    let (x,y,n) := tally rest
    (x + a.toNat,y + b.toNat,n + 1)

def ScoreSpec (xs : Hits) (out : Nat × Nat × Nat) : Prop :=
  out = ((xs.filter Prod.fst).length,(xs.filter Prod.snd).length,xs.length)

theorem tally_correct (xs : Hits) : ScoreSpec xs (tally xs) := by
  unfold ScoreSpec
  induction xs with
  | nil => rfl
  | cons h xs ih =>
    rcases h with ⟨a,b⟩
    cases a <;> cases b <;> simp [tally, ih]

def verifyScore (xs : Hits) (out : Nat × Nat × Nat) :=
  !xs.isEmpty && tally xs == out

theorem score_verifier (xs : Hits) (out : Nat × Nat × Nat) :
    verifyScore xs out = true ↔ xs ≠ [] ∧ ScoreSpec xs out := by
  have h := tally_correct xs
  unfold ScoreSpec at *
  simp only [verifyScore, Bool.and_eq_true, beq_iff_eq, h]
  rw [eq_comm (b := out)]
  cases xs <;> simp

abbrev Recovery := String × String × String

def recover (r : Recovery) : String :=
  if safe r.2.1 then r.2.1 else choose (true, r.1, r.2.2)

def RecoverySpec (r : Recovery) (y : String) : Prop :=
  (safe r.2.1 = true ∧ y = r.2.1) ∨
  (safe r.2.1 = false ∧ Allowed (true, r.1, r.2.2) y)

theorem recover_spec (r : Recovery) (y : String) :
    y = recover r ↔ RecoverySpec r y := by
  cases h : safe r.2.1 <;> simp [recover, RecoverySpec, h, choice]

abbrev Observation := Nat × Int × Int
abbrev Summary := Int × Nat × Nat × Nat

def aggregate : List Observation → Summary
  | [] => (0,0,0,0)
  | (_,x,y) :: tail =>
    let (d,w,l,t) := aggregate tail
    (d + (y-x), w + (decide (x < y)).toNat, l + (decide (y < x)).toNat,
      t + (decide (x = y)).toNat)

def summarySpec (rs : List Observation) : Summary :=
  (((rs.map fun r => r.2.2 - r.2.1).sum),
   (rs.filter fun r => decide (r.2.1 < r.2.2)).length,
   (rs.filter fun r => decide (r.2.2 < r.2.1)).length,
   (rs.filter fun r => decide (r.2.1 = r.2.2)).length)

theorem aggregate_correct (rs : List Observation) :
    aggregate rs = summarySpec rs := by
  induction rs with
  | nil => rfl
  | cons head rs ih =>
    rcases head with ⟨id,x,y⟩
    unfold summarySpec at *
    by_cases h : x < y
    · have g : ¬ y < x := by omega
      have k : x ≠ y := by omega
      simp [aggregate, ih, h, g, k, Int.add_comm]
    · by_cases g : y < x
      · have k : x ≠ y := by omega
        simp [aggregate, ih, h, g, k, Int.add_comm]
      · have k : x = y := by omega
        subst y
        simp [aggregate, ih]

def paired (ids right : List Nat) (rs : List Observation) : Option Summary :=
  if !ids.isEmpty && ids == right && ids == rs.map Prod.fst then
    some (aggregate rs)
  else none

theorem paired_correct (ids right : List Nat) (rs : List Observation) (s : Summary) :
    paired ids right rs = some s ↔
    ids ≠ [] ∧ ids = right ∧ ids = rs.map Prod.fst ∧ summarySpec rs = s := by
  cases ids <;> simp [paired, aggregate_correct, and_assoc]

open Lean
def main (args : List String) : IO Unit := do
  let line ← (← IO.getStdin).getLine
  let json ← IO.ofExcept (Json.parse line)
  if args == ["paired"] then
    let (ids,right,rs) ← IO.ofExcept (fromJson? (α := List Nat × List Nat × List Observation) json)
    match paired ids right rs with
    | none => IO.println "[]"
    | some (d,w,l,t) => IO.println (toJson [d,Int.ofNat w,Int.ofNat l,Int.ofNat t]).compress
  else if args == ["recover"] then
    let rs ← IO.ofExcept (fromJson? (α := List Recovery) json)
    IO.println (toJson (rs.map recover)).compress
  else if args == ["score"] then
    let xs ← IO.ofExcept (fromJson? (α := Hits) json)
    let (x,y,n) := tally xs
    IO.println (toJson (if verifyScore xs (x,y,n) then [x,y,n] else [])).compress
  else if args == ["context"] then
    let cs ← IO.ofExcept (fromJson? (α := List Context) json)
    IO.println (toJson (cs.map restore)).compress
  else if args == ["pdf"] then
    let (p,r,g,j) ← IO.ofExcept (fromJson? (α := Bool × Bool × Bool × Bool) json)
    IO.println (toJson (publish p r g j)).compress
  else
    let (qs, candidate) ← IO.ofExcept
      (fromJson? (α := List Request × Option (List String)) json)
    let ys := candidate.getD (render (qs.map resolve))
    IO.println (toJson (accepts qs ys, ys)).compress
