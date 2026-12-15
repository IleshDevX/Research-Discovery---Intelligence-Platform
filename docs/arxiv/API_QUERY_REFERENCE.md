# arXiv Query API Technical Reference

> **Phase:** 02 — arXiv API Capability Analysis  
> **Document ID:** ARX-02  
> **Endpoint:** `https://export.arxiv.org/api/query` (HTTP `GET` or `POST`)  
> **Official Source:** `https://info.arxiv.org/help/api/user-manual.html`

---

## 1. Request Query Parameters

| Parameter | Type | Default | Official Behavior & Platform Rules |
|---|---|---|---|
| `search_query` | String | `None` | Structured search expression using field prefixes, quotes, boolean operators, and grouping. |
| `id_list` | Comma-delimited string | `None` | Specific arXiv IDs (e.g. `1706.03762,hep-th/9901001`). **Interaction rule:** if `id_list` only → returns those articles; if `search_query` only → returns matching articles; if **both** → filters `id_list` to entries matching `search_query`. |
| `start` | Integer ($\ge 0$) | `0` | 0-based index of the first returned entry for pagination. |
| `max_results` | Integer | `10` | Maximum entries per response. Official ceiling is **2,000 per single request**; total reachable offset (`start + max_results`) is bounded at **30,000**. |
| `sortBy` | Enum | `relevance` | Allowed values: `relevance`, `lastUpdatedDate`, `submittedDate`. **Ignored when only `id_list` is used** (entries return in requested order). |
| `sortOrder` | Enum | `descending` | Allowed values: `ascending`, `descending`. |

---

## 2. Documented Searchable Field Prefixes

| Prefix | Meaning | Example | Notes |
|---|---|---|---|
| `ti` | Title | `ti:"attention is all you need"` | Matches paper title words/phrases. |
| `au` | Author | `au:"Yoshua Bengio"` or `au:bengio_y` | Exact author disambiguation is not guaranteed (no ORCID). |
| `abs` | Abstract | `abs:"clinical decision support"` | Searches abstract text only. |
| `co` | Comments | `co:"accepted at NeurIPS"` | Searches author-supplied `<arxiv:comment>` text. |
| `jr` | Journal Reference | `jr:Nature` | Searches `<arxiv:journal_ref>` (only present when author added it). |
| `cat` | Subject Category | `cat:cs.LG` | Exact official archive or category code (e.g., `cs.AI`, `stat.ML`). |
| `rn` | Report Number | `rn:CERN-TH-2023` | Searches institutional report numbers. |
| `id` | arXiv Identifier | `id:2303.08774` | Allows weaving IDs inside Boolean expressions (`search_query`). |
| `all` | All Fields | `all:"supply chain"` | Searches across all indexed metadata fields. |

### 2.1 Submission Date Range Filter (`submittedDate`)
* **Syntax:** `submittedDate:[YYYYMMDDHHMM TO YYYYMMDDHHMM]` (GMT/UTC timestamps).
* **Example:** `cat:cs.AI AND submittedDate:[202401010000 TO 202412312359]`.
* **Critical Constraint:** `lastUpdatedDate` is **NOT** supported as a `search_query` prefix; it works **only** in `sortBy=lastUpdatedDate`.

---

## 3. Boolean Operators, Exact Phrases & Grouping

| Construct | Syntax | URL Encoding Notes |
|---|---|---|
| **Logical AND** | `AND` | Must be uppercase (`ti:transformer AND cat:cs.CL`). Space/URL `+` separates tokens (`+AND+`). |
| **Logical OR** | `OR` | Must be uppercase (`cat:cs.AI OR cat:cs.LG`). |
| **Logical Exclusion** | `ANDNOT` | Must be uppercase (`all:diffusion ANDNOT all:biology`). |
| **Exact Phrase** | `"..."` | Wrap multi-word phrases in double quotes (`abs:"supply chain"`). |
| **Grouping** | `(...)` | Parentheses **must** be URL-encoded as `%28` and `%29` in raw HTTP URLs. |

**Compiled Example (Logistics Delay Prediction):**
```text
(%28all:"machine learning"+OR+all:"deep learning"%29+AND+%28all:"logistics"+OR+all:"supply chain"%29+AND+all:"delay prediction")
```
*(In backend `query_builder.py`, `HTTPX` handles percent-encoding cleanly when passed an explicit AST-compiled string.)*

---

## 4. arXiv Identifier Formats (Legacy, Modern & Versioned)

| Era / Type | Canonical Pattern | Examples | Notes |
|---|---|---|---|
| **Legacy (Pre-April 2007)** | `<archive>[.<subj>]/YYMMNNN` | `hep-th/9901001`, `math.QA/0309123` | Must preserve slash `/` in `id` and `id_list`. |
| **Modern (Apr 2007 – Dec 2014)** | `YYMM.NNNN` (4-digit seq) | `0710.3491`, `1412.6980` | 4 digits after the dot. |
| **Modern (Jan 2015 – Present)** | `YYMM.NNNNN` (5-digit seq) | `1706.03762`, `2303.08774` | 5 digits after the dot. |
| **Version-Pinned ID** | `<base_id>v<N>` | `1706.03762v5`, `hep-th/9901001v1` | Fetches exact snapshot `vN` via `id_list`. Omitting `vN` resolves to the latest active version. |

---

## 5. Official arXiv Subject Taxonomy Summary (`https://arxiv.org/category_taxonomy`)

| Top-Level Group / Archive | Representative Subject Classes |
|---|---|
| **Computer Science (`cs`)** | `cs.AI`, `cs.CL`, `cs.CV`, `cs.LG`, `cs.RO`, `cs.SE`, `cs.CR`, `cs.DB`, `cs.DC`, `cs.DS`, `cs.IR`, `cs.NE` |
| **Mathematics (`math`)** | `math.AG`, `math.AP`, `math.CO`, `math.DS`, `math.FA`, `math.NT`, `math.OC`, `math.PR`, `math.ST` |
| **Physics (split archives)** | `astro-ph.*`, `cond-mat.*`, `gr-qc`, `hep-ex`, `hep-lat`, `hep-ph`, `hep-th`, `math-ph`, `nlin.*`, `nucl-ex`, `nucl-th`, `physics.*`, `quant-ph` |
| **Quantitative Biology (`q-bio`)** | `q-bio.BM`, `q-bio.CB`, `q-bio.GN`, `q-bio.MN`, `q-bio.NC`, `q-bio.OT`, `q-bio.PE`, `q-bio.QM`, `q-bio.SC`, `q-bio.TO` |
| **Quantitative Finance (`q-fin`)** | `q-fin.CP`, `q-fin.EC`, `q-fin.GN`, `q-fin.MF`, `q-fin.PM`, `q-fin.PR`, `q-fin.RM`, `q-fin.ST`, `q-fin.TR` |
| **Statistics (`stat`)** | `stat.AP`, `stat.CO`, `stat.ME`, `stat.ML`, `stat.OT`, `stat.TH` |
| **Electrical Eng. & Systems (`eess`)** | `eess.AS`, `eess.IV`, `eess.SP`, `eess.SY` |
| **Economics (`econ`)** | `econ.EM`, `econ.GN`, `econ.TH` |
