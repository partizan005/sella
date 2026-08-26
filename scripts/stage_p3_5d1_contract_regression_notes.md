# P3.5D.1 regression root cause

The regression was caused by merging two older assumptions into the final P3.5D release candidate after the commercial/payment contract had already changed:

- an earlier Business pricing direction of 10,000 RUB was used instead of the approved 9,900 RUB;
- the 20,000 RUB Platega final-charge limit was treated as global even though support later clarified that crypto has no payment limit.

Prevention added in P3.5D.1:

- exact approved prices and provider amounts are asserted by static regression checks;
- Pro crypto 20,989.50 RUB is explicitly required by the regression gate;
- the 20,000 RUB constant is named and enforced as fiat-only;
- public legal copy avoids exposing provider-internal limit mechanics;
- the Stage report preserves the final provider contract as release evidence.
