#!/usr/bin/env python3
"""lifetime_check - Rust-style borrow checker and lifetime analyzer."""
import sys, json
from dataclasses import dataclass, field
from enum import Enum

class BorrowKind(Enum):
    SHARED = "shared"
    MUTABLE = "mutable"

@dataclass
class Lifetime:
    name: str
    start: int
    end: int = -1
    def active_at(self, point): return self.start <= point and (self.end == -1 or point <= self.end)

@dataclass
class Borrow:
    var: str; kind: BorrowKind; lifetime: Lifetime; borrower: str

class BorrowChecker:
    def __init__(self):
        self.vars = {}
        self.borrows = []
        self.errors = []
        self.point = 0
    
    def declare(self, name, mutable=True):
        self.vars[name] = {"mutable": mutable, "alive": True, "moved": False}
    
    def borrow(self, var, borrower, kind=BorrowKind.SHARED):
        if var not in self.vars:
            self.errors.append(f"L{self.point}: Cannot borrow undeclared `{var}`"); return
        if self.vars[var]["moved"]:
            self.errors.append(f"L{self.point}: Cannot borrow moved `{var}`"); return
        if kind == BorrowKind.MUTABLE and not self.vars[var]["mutable"]:
            self.errors.append(f"L{self.point}: Cannot mutably borrow immutable `{var}`"); return
        active = [b for b in self.borrows if b.var == var and b.lifetime.active_at(self.point)]
        if kind == BorrowKind.MUTABLE and active:
            self.errors.append(f"L{self.point}: Cannot mutably borrow `{var}` — already borrowed by {[b.borrower for b in active]}")
        elif kind == BorrowKind.SHARED and any(b.kind == BorrowKind.MUTABLE for b in active):
            self.errors.append(f"L{self.point}: Cannot share-borrow `{var}` — mutably borrowed")
        else:
            lt = Lifetime(f"'{borrower}", self.point)
            self.borrows.append(Borrow(var, kind, lt, borrower))
    
    def release(self, borrower):
        for b in self.borrows:
            if b.borrower == borrower and b.lifetime.end == -1:
                b.lifetime.end = self.point
    
    def move_var(self, src, dest):
        if src not in self.vars:
            self.errors.append(f"L{self.point}: Cannot move undeclared `{src}`"); return
        if self.vars[src]["moved"]:
            self.errors.append(f"L{self.point}: Use of moved value `{src}`"); return
        active = [b for b in self.borrows if b.var == src and b.lifetime.active_at(self.point)]
        if active:
            self.errors.append(f"L{self.point}: Cannot move `{src}` while borrowed"); return
        self.vars[src]["moved"] = True
        self.declare(dest, self.vars[src]["mutable"])
    
    def use_var(self, var):
        if var not in self.vars:
            self.errors.append(f"L{self.point}: Undeclared `{var}`")
        elif self.vars[var]["moved"]:
            self.errors.append(f"L{self.point}: Use of moved value `{var}`")
    
    def advance(self): self.point += 1
    
    def report(self):
        return {"errors": self.errors, "borrows": [{"var": b.var, "kind": b.kind.value, "by": b.borrower,
                "from": b.lifetime.start, "to": b.lifetime.end} for b in self.borrows]}

def main():
    bc = BorrowChecker()
    print("Borrow checker demo\n")
    
    bc.declare("data", mutable=True)
    bc.advance()
    bc.borrow("data", "reader1", BorrowKind.SHARED)
    bc.advance()
    bc.borrow("data", "reader2", BorrowKind.SHARED)
    bc.advance()
    print("1. Two shared borrows: OK" if not bc.errors else f"1. {bc.errors}")
    
    bc.borrow("data", "writer", BorrowKind.MUTABLE)
    print(f"2. Mut borrow while shared: {bc.errors[-1]}" if bc.errors else "2. OK")
    bc.advance()
    
    bc.release("reader1"); bc.release("reader2")
    bc.advance()
    old_len = len(bc.errors)
    bc.borrow("data", "writer2", BorrowKind.MUTABLE)
    print(f"3. Mut borrow after release: {'OK' if len(bc.errors) == old_len else bc.errors[-1]}")
    bc.advance()
    
    bc.declare("vec", mutable=True)
    bc.advance()
    bc.move_var("vec", "vec2")
    bc.advance()
    bc.use_var("vec")
    print(f"4. Use after move: {bc.errors[-1]}")
    
    print(f"\nFull report: {json.dumps(bc.report(), indent=2)}")

if __name__ == "__main__":
    main()
