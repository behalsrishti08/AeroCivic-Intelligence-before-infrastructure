# Vendored: AeroCivic decision package v0.1

- Source: `aerocivic_decision_v01.zip` (SHA-256 `e206462faca39e1d1dee2e92bcb77936f9a9c1eef5487a8a2a2080c6ec6edabb`), received 2026-11-30.
- Author: the project owner (confirmed 2026-11-30). License: Apache-2.0, same as the repository (`/LICENSE`).
- Change from the original: `decision.py` imports `economics` and `regional` relatively, with a fallback to the original top-level import. Every other file is byte-identical (hashes below are of the ORIGINAL files).
- Use from the product: only through `experimental/lab/decision_bridge.py`. Known weaknesses of direct use (audit 2026-11-30): `comparable()` checks test counts, not test identities; `intelligence_value` names a relative cost difference `roi`; `reversal` is positional; `minimum_infrastructure` reports a failed constraint gate as 'operational sufficiency not established'; `compatibility` accepts any rule source string; `evidence_gaps` treats a reference string as evidence. The bridge closes each of these; `tests/test_decision_bridge.py` proves it.

## Original file hashes (SHA-256)

- `README.md` `706ed77aa915f592953d795b343a79e371bd2d32d87cc88eebb0d15936134c6c`
- `decision.py` `9f8f3234bc9fed4ab8a9ce0b440d790b85e45b6099b75aa35c5f97b39aa084c6`
- `economics.py` `c638cdde0710f6094fdc4d59bfa24bb198012c9e681212de3df2be87d1641cab`
- `engineering.py` `934838cddb9934bb848a3fc3ceaa93f3d75bbf4dfd10322bec884fb74293bf15`
- `regional.py` `5ebc34f54d1a5e6b3aeb9e4de79c2d216422631b859bbaf8a5f455a38367271a`
- `test_decision.py` `08d8068d1a6c093af142cea1710d282c6dc49cc13c2bf90f9d24968d97088b49`
- `test_economics.py` `232f58988ff89e6775d9b634da44ec16af2efff37dc25d60eb9cd3c07bb4e954`
- `test_engineering.py` `c0f9869a980e31171e81b945335820552f223004199ac5c9c07dfd66d89176de`
- `test_regional.py` `06a8d6ce3f6328a9e7f37fed25bb814785707d4c296bcac778d78c709807077f`
- `test_results.txt` `68047cc097956f4235c38fe4de7671ac3ffd060577db8eab040b7aa1b9c041ac`
