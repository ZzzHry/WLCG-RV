# Search-method provenance

| Method | Paper DOI | Repository | Pinned commit |
|---|---|---|---|
| SOA | 10.1038/s41598-026-36691-z | https://github.com/MohammedQaraad/SOA | 3bec26756803b57130f604460308549c9fca4a6a |
| dMShOA implementation | 10.3390/biomimetics11030183 | https://github.com/imaberro/Surgical-Scheduling-GA-dPSO-SBOA-dMSHOA | 0d82533375781c29e7b872e4d4981ac9c0c1569e |
| EOOA | 10.3390/biomimetics11080545 | https://github.com/Yacine-Bouali/Enhanced-Osprey-Optimization-Algorithm-EOOA-Python-code | 5a0a02e7289cc399b9e0a7a0d9b9f665f13b675d |
| ARDO | 10.1016/j.swevo.2026.102438 | https://github.com/windchantofjade/ARDO-optimizer | bbad85b126d272fbe174939b2dcad34d84eaccdf |
| ZOA-BTS | 10.1016/j.rineng.2026.111596 | https://github.com/amirali9776/ZOA-BTS | 4954ade97f6c7f726f2d40460c823db743473ee3 |

SOA is extracted from the upstream notebook with a tied-fitness zero-denominator guard. dMShOA is the discrete implementation in the2026 surgery-scheduling paper; its underlying MShOA predates that paper. EOOA uses elapsed-time stage progress. ARDO/ZOA-BTS are Python translations with elapsed-time stage progress. All five use the same original-objective MIP neighborhood-repair interface, not original-domain decoders. The package does not claim authorship of these algorithms.

Fetch recipes contain only integration edits and pinned source hashes. Original MATLAB reference files can be inspected in the linked commits. Public availability alone does not establish a permissive redistribution license.
