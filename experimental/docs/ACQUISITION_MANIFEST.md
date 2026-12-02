# Acquisition manifest

Source of truth: `experimental/data/official/MANIFEST.json`. **Reuse terms are not reviewed for any document** (see docs/REUSE_REVIEW_TABLE.md); auto-download needs your `REUSE_REVIEWED.json`. Files you already downloaded are ingested from `experimental/_incoming/` or `experimental/inbox/` (matched by filename or SHA-256), so nothing is downloaded twice. Supplied files are private working copies (git-ignored).

| id | publisher | version | acquire | status now | expected file / where |
|---|---|---|---|---|---|
| fdot-business-plan | FDOT Aviation | Nov 2025 (final) | auto | INGESTED (local file) | `fdot-aam-business-plan-_nov_2025_final.pdf` https://fdotwww.blob.core.windows.net/sitefinity/docs/default-source/aviation/aam/fdot-aam-business-plan-_nov_2025_final.pdf |
| fdot-aam-exec-summary | FDOT Aviation | June 28, 2022 (final) | auto | blocked: reuse not reviewed | `fdot_aam_exec_summary.pdf` https://fdotwww.blob.core.windows.net/sitefinity/docs/default-source/aviation/fdot-aam-executive-summary---june-28-2022-final.pdf |
| fdot-aamwg-report | FDOT Aviation | Aug 10, 2023 | auto | blocked: reuse not reviewed | `fdot_aamwg_report.pdf` https://fdotwww.blob.core.windows.net/sitefinity/docs/default-source/aviation/pdfs/fdot-aamwg-final-report---august-10-2023.pdf |
| fdot-landuse-guidebook | FDOT Aviation | September 2024 (PDF modified 2026-03-27) | manual | INGESTED (local file) | `fdot-aam-land-use-compatibility-and-site-approval-guidebook---sept-2024-final.pdf` https://fdot.gov/aviation/advanced-air-mobility (find 'Land Use Compatibility and Site Approval Guidebook', Sept 2024) |
| faa-eb105a | FAA | EB 105A, Dec 27, 2024 (FAA Airport Engineering Division AAS-100) | auto | INGESTED (local file) | `eb_105a_vertiports.pdf` https://www.faa.gov/airports/engineering/engineering_briefs/eb_105a_vertiports |
| faa-ac-150-5390-4 | FAA | draft; comment deadline 2027-01-11 per FAA page updated 2026-10-23 | auto | blocked: reuse not reviewed | `faa_ac_150_5390_4.html` https://www.faa.gov/regulations_policies/advisory_circulars/index.cfm/go/document.information/documentID/1045778 |
| palm-beach-uldc-art4 | Palm Beach County | Supplement 32 (printed 10/25) | auto | in frozen corpus | `pbc_article4.pdf` https://pbc.gov/uldc/pdf/Article4.pdf |
| palm-beach-uldc-art5 | Palm Beach County | as printed | auto | blocked: reuse not reviewed | `pbc_article5.pdf` https://pbc.gov/uldc/pdf/Article5.pdf |
| palm-beach-uldc-art3 | Palm Beach County | as printed | auto | blocked: reuse not reviewed | `pbc_article3.pdf` https://pbc.gov/uldc/pdf/Article3.pdf |
| pbc-uldc-art16 | Palm Beach County | as printed | manual | MISSING: you must supply | `pbc_article16.pdf` Listed on https://pbc.gov/uldc/ (Articles in PDF > 16 Airport Regulations). Likely https://pbc.gov/uldc/pdf/Article16.pdf (inferred from the Article3/Article4 URL pattern; NOT yet seen). Contains a Heliport/Vertiports section (per the Loxahatchee Groves supplement table of contents). |
| orlando-aam-env-memo | City of Orlando | Feb 2021 | auto | blocked: reuse not reviewed | `orlando_aam_env_memo.pdf` https://orlando.gov/files/sharedassets/public/v/1/initiatives/future-ready/aam-transportation-environmental-tech-memo.pdf |
| orlando-ldc | City of Orlando | current | manual | MISSING: you must supply | `orlando_ldc.pdf` Orlando Land Development Code = Chapters 58-68 of the Orlando City Code (Municode). Needed: Chapter 58 Part 1 use tables (and any heliport/airport use provisions). Save from Municode or the City Planning page as PDF; third-party mirrors (zoneomics) are NOT used. |
| orange-aam-feasibility-2026 | Orange County | June 2026 | auto | blocked: reuse not reviewed | `orange_aam_feasibility_2026.pdf` https://www.orangecountyfl.net/Portals/0/Library/Innovation/docs/AAM%20Recommendations%20Report%20v4%20clean.pdf |
| lakeland-ldc | City of Lakeland | as printed | auto | blocked: reuse not reviewed | `lakeland_ldc.pdf` https://lakelandgov.net/media/2871/article-4-general-site-development-standards.pdf |
| lakeland-ldc-other | City of Lakeland | current | manual | MISSING: you must supply | `lakeland_ldc_other.pdf` Lakeland LDC landing page: https://lakelandgov.net/departments/community-economic-development/land-development-code/ ; Article 2.6 Master Use List and Article 5 specific-use standards still needed (Article 2.3 permitted-uses table is listed separately as lakeland-ldc-art2-permitted). |
| lakeland-comp-plan | City of Lakeland | eff. 2026-01-20 | auto | blocked: reuse not reviewed | `lakeland_comp_plan.pdf` https://www.lakelandgov.net/media/22876/comp-plan_effective-01-20-26_ord-6132__.pdf |
| polk-ldc | Polk County | current | manual | MISSING: you must supply | `polk_ldc.pdf` Polk County LDC chapters are hosted as PDFs on the county's Municode library blob (seen: mcclibrary.blob.core.usgovcloudapi.net/codecontent/17014/396084/007_Chapter%206%20-%20Resource%20Protection.pdf, 'Revised March, 2019'); get Chapter 2 (Land Use Districts and Regulations) and Chapter 3 (Conditional Uses) from the link on https://www.polkfl.gov/?p=376. Check the revision date printed on each file. |
| nasa-vertiport-considerations | NASA (Mendonca, Murphy, Patterson, Alexander, Juarez, Harper) | Aug 2022 (PDF dated 2022-08-19) | manual | INGESTED (local file) | `Vertiport Considerations Paper Final v2.pdf`  |
| lakeland-ch14-aviation | City of Lakeland | as supplied (edition not printed in extract) | manual | INGESTED (local file) | `Chapter_14_AVIATION.docx`  |
| lakeland-ldc-art2-permitted | City of Lakeland | Supp. No. 4 (as printed) | auto | blocked: reuse not reviewed | `23___permitted_uses.docx` https://www.lakelandgov.net/media/18902/23___permitted_uses.docx |

Datasets: FAA DOF `12-FL.Dat` (zip sha256 3eedb38b…, file sha256 4ecca530…, data currency 09/27/26, README dated 2026-05-21) at `experimental/cache/dof/12-FL.dat` (git-ignored).


## Added 2026-11-28 (planning and dependency expansion; see MANIFEST.json for URLs; all reuse_status "not reviewed")
| id | publisher | version | mode | status |
|---|---|---|---|---|
| fdot-aam-minimum-standards-gap-2022 | FDOT | June 2022 (unverified) | auto | not fetched; identity/version unverified |
| usdot-aam-national-strategy-2025 | USDOT | 2025 (title/cover year differ) | manual | MISSING: you supply PDF |
| usdot-aam-comprehensive-plan-2025 | USDOT | 2025 | auto | blocked: reuse not reviewed |
| faa-aam-infrastructure-page | FAA | living page | manual html | MISSING: dated snapshot + SHA |
| zhao-2022-tampa-bay-uam-environment | Zhao et al. (research) | 2022 | manual | research evidence; Elsevier copyright, no redistribution |
| nrel-faa-vertiport-electrical-study | NREL/FAA | see manifest | auto | blocked: reuse not reviewed |
| nrel-charging-hazards-2023 | NREL | 2023 | auto | blocked: reuse not reviewed |
| faa-order-1050-1g | FAA | see manifest | auto | blocked: reuse not reviewed |
| fl-hb1093-senate-summary-2026 | FL Senate | 2026 | manual html | MISSING: enrolled text also needed |
| goaa-itn-25-141-mco-vertiport | GOAA | 2025 | manual | MISSING: you supply |
