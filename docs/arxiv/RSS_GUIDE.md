# arXiv RSS & Atom Feeds Integration Guide

> **Phase:** 02 — arXiv API Capability Analysis  
> **Document ID:** ARX-06  
> **Endpoints:** `https://rss.arxiv.org/rss/<cats>` and `https://rss.arxiv.org/atom/<cats>`  
> **Official Source:** `https://info.arxiv.org/help/rss.html`

---

## 1. Supported Feed Endpoints & Formats

| Format | Endpoint Pattern | Notes |
|---|---|---|
| **RSS 2.0** | `https://rss.arxiv.org/rss/<archive_or_cat>` | Legacy RSS 0.91 and 1.0 are deprecated/unsupported. Declares `xmlns:arxiv`, `xmlns:dc`, `xmlns:atom`, `xmlns:content`. |
| **Atom 1.0** | `https://rss.arxiv.org/atom/<archive_or_cat>` | Preferred machine-parsing format in platform (`defusedxml` + `Feedparser` compatibility). |

### Multi-Category Feeds
* Combine multiple archives or categories using `+`: e.g., `https://rss.arxiv.org/atom/cs.AI+cs.LG+stat.ML`.
* Combined feeds are capped at **2,000 items** per feed response.

---

## 2. Update Schedule & Empty Feed Handling

1. **Daily Schedule:** Updated once daily around **midnight Eastern Time (EST/EDT)** following arXiv's announcement cycle (Monday–Friday announcements).
2. **Skip Days & Rollover Windows:** Feeds contain **0 entries** on Saturdays, Sundays, arXiv holidays, and during pre-announcement rollover windows (verified empirically during Phase 02 testing on `rss.arxiv.org/atom/cs.AI` and `rss.arxiv.org/rss/cs.AI` returning HTTP `200` with 0 entries).
3. **Engineering Rule:** An HTTP `200` feed with `0` entries is a **valid no-op state**—log `0` new items in `sync_logs` and never treat it as an error or alert failure.

---

## 3. Role in Research Monitoring Engine (Engine 6)

* **Subscription Matching:** Consolidate active user category subscriptions into batched `+`-joined RSS/Atom pulls once daily (plus optional throttled Query API checks for fine-grained author/keyword alerts).
* **Deduplication:** Extract canonical `arxiv_id` from each feed entry `<id>` / `<link>`, deduplicate against `papers` and prior `notifications` per `subscription_id`, and route all RSS fetches through the centralized 3-second Redis rate limiter.
