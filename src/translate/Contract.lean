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

open Lean
def main (args : List String) : IO Unit := do
  let line ← (← IO.getStdin).getLine
  let json ← IO.ofExcept (Json.parse line)
  if args == ["pdf"] then
    let (p,r,g,j) ← IO.ofExcept (fromJson? (α := Bool × Bool × Bool × Bool) json)
    IO.println (toJson (publish p r g j)).compress
  else
    let (qs, candidate) ← IO.ofExcept
      (fromJson? (α := List Request × Option (List String)) json)
    let ys := candidate.getD (render (qs.map resolve))
    IO.println (toJson (accepts qs ys, ys)).compress
