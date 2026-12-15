# arXiv Terms of Use, Licensing & Attribution Policy

> **Phase:** 02 — arXiv API Capability Analysis  
> **Document ID:** ARX-07  
> **Official Source:** `https://info.arxiv.org/help/api/tou.html`

---

## 1. Operational Terms of Use

1. **Rate & Connection Limit:**
   * Maximum **1 request every 3 seconds**, restricted to **1 simultaneous connection** across all servers/workers controlled by this application.
   * Automated bots/scrapers exceeding limits risk IP bans or HTTP `429`/`503` blocks.
2. **User-Agent Identification:**
   * All backend HTTPX requests to `export.arxiv.org`, `oaipmh.arxiv.org`, and `rss.arxiv.org` must send a clear, honest `User-Agent` header identifying the application and contact address.

---

## 2. Metadata vs. Full-Text E-Print Licensing

| Asset Class | Legal Status on arXiv | Platform Enforcement Rule |
|---|---|---|
| **Descriptive Metadata** (title, abstract, authors, categories, dates, DOI, `journal_ref`, comments) | Dedicated to the public domain under **Creative Commons Zero (CC0 1.0)** | Safe to store, index, normalize, embed (`pgvector`), and aggregate in PostgreSQL. |
| **Full-Text E-Prints / PDFs** | **Not CC0.** Authors grant arXiv a non-exclusive distribution license, or publish under a specific **Creative Commons license** (e.g., `CC BY 4.0`, `CC BY-NC-SA 4.0`) recorded in `<license>` of OAI-PMH `arXiv`/`arXivRaw`. | **Never** bulk-mirror, host, or publicly redistribute PDFs. Inspect `license_uri`; stream PDFs ephemerally only to authenticated Reading Workspace sessions (`Cache-Control: no-store`) when legally/technically supported, and always provide direct canonical `https://arxiv.org/abs/<id>` and `https://arxiv.org/pdf/<id>` links. |

---

## 3. Attribution & Non-Endorsement

* **Mandatory Acknowledgment:** Displayed in the global application footer and `/about` page:  
  > *"Thank you to arXiv for use of its open access interoperability."*
* **Branding Constraint:** Never use arXiv logos, official color branding, or wording that implies arXiv endorsement or affiliation.
* **Commercial Review:** If the platform ever transitions from academic/non-commercial deployment to commercial operation, review arXivLabs / commercial API terms before launch.
