Public genetics and drug APIs used by this repo's skills: what works, what is dead, and what to distrust.

Every line was tested with a live request on 2026-11-16 unless marked "untested".
These services change often (three of the entries below changed within the last
two years), so when a script fails, retest here first and update the date.

General rules: set a `User-Agent` (PanelApp, CPIC and ClinPGx return 403 to
Python's default, and PanelApp also rejects one containing `python-urllib`); stay
under 3 requests a second for NCBI; send nothing that identifies a person (SECURITY.md rule 10).

## Variants

| Service | Endpoint | Notes |
|---|---|---|
| NCBI Variation (dbSNP) | `https://api.ncbi.nlm.nih.gov/variation/v0/refsnp/{number}` | Positions on GRCh37 and GRCh38, plus-strand alleles, per-allele ClinVar and frequencies. **SPDI positions are 0-based**: add 1. A merged rsID returns `merged_snapshot_data.merged_into`. |
| | `.../variation/v0/spdi/NC_000019.10:44908683:T:C/rsids` | position and alleles to rsID |
| NCBI E-utilities | `https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi?db=clinvar&term=LDLR[gene]+AND+clinsig_pathogenic[prop]&retmode=json` then `esummary.fcgi?db=clinvar&id=...` | ClinVar by gene without the bulk file. `germline_classification.review_status` carries the stars. |
| ClinVar bulk | `https://ftp.ncbi.nlm.nih.gov/pub/clinvar/vcf_GRCh37/clinvar.vcf.gz` (and `vcf_GRCh38`) | 202 MB each, weekly. `CLNSIG`, `CLNREVSTAT`, `GENEINFO`, `RS`, `CLNDN`; underscores for spaces; no `chr` prefix. `tab_delimited/variant_summary.txt.gz` (458 MB) has both builds in one file. |
| Ensembl REST | `https://rest.ensembl.org/vep/human/id/{rsID}?AlphaMissense=1&CADD=1&REVEL=1&SpliceAI=1&canonical=1&pick=1` | Consequence and in-silico scores, keyless. Also `vep/human/hgvs/{HGVS}`, `variation/human/{rsID}`, `variant_recoder/human/{id}`. GRCh38; `grch37.rest.ensembl.org` for GRCh37. Send `Content-Type: application/json`. A transcript HGVS input returns alleles on the transcript's strand. |
| | `https://grch37.rest.ensembl.org/map/human/GRCh37/19:45411941..45411941:1/GRCh38` | liftover |
| gnomAD | POST `https://gnomad.broadinstitute.org/api` with GraphQL, e.g. `{ variant(variantId: "19-44908684-T-C", dataset: gnomad_r4) { genome { ac an homozygote_count populations { id ac an } } } }` | v4 is GRCh38, `gnomad_r2_1` is GRCh37. Rate limiting is strict and undocumented: a few queries a minute. Not scripted yet: `variant.py info` prints gnomAD v4 frequencies from dbSNP, which covers variants that have an rsID. It does not cover variants without one, homozygote counts, per-population filtering frequency, or gene constraint (how intolerant a gene is to damaging variants), all of which need this API (TODO.md). |
| GWAS Catalog **v2** | `https://www.ebi.ac.uk/gwas/rest/api/v2/associations?rs_id={rsID}&sort=p_value&direction=asc` | **v1 (`/singleNucleotidePolymorphisms/...`) returns 410 Gone.** `p_value` underflows to 0.0: use `pvalue_mantissa` and `pvalue_exponent`. Effect alleles are as the paper reported them. |
| LitVar2 | `https://www.ncbi.nlm.nih.gov/research/litvar2-api/variant/autocomplete/?query={rsID or 'HFE C282Y'}` then `variant/get/{_id urlencoded}/publications` | Variant to PMIDs by text mining; also resolves gene + protein change to an rsID. |
| ClinGen Allele Registry | `https://reg.clinicalgenome.org/allele?hgvs=NC_000019.10:g.44908684T%3EC` | canonical allele ID, all builds |
| PGS Catalog | `https://www.pgscatalog.org/rest/trait/search?term=<trait>`, `rest/score/search?trait_id=<MONDO id>` | Search the trait by term first. Each score lists its GWAS ancestry, which is often almost all European. |
| AlphaGenome Atlas (Google DeepMind) | gRPC to `gdmscience.googleapis.com`, through the `alphagenome` skill only | Precomputed regulatory, splicing and protein impact (AVI score) for every single-letter change. Needs a key; not yet exercised with one. No key is needed for the website, `https://alphagenome.google/atlas`. |
| MyVariant.info | `https://myvariant.info/v1/query?q=dbsnp.rsid:rs429358` | Works, but **stale**: built 2025-06-24 on ClinVar 2025-05 and gnomAD 2.1.1, hg19 by default. Not used. Never take a ClinVar classification from it. |
| SNPedia | | **Unusable from scripts** (bot challenge, 403), and largely frozen since 2019. |
| OMIM | | API needs a registered key (400 without one). |

## Genes for a condition

| Service | Endpoint | Notes |
|---|---|---|
| PanelApp (Genomics England) | `https://panelapp.genomicsengland.co.uk/api/v1/panels/?page=N`, `.../panels/{id}/`, `.../genes/{symbol}/` | Expert-reviewed diagnostic panels; `confidence_level` "3" is green. **`?search=` does not filter**: page through all (about 430) and match locally. |
| ClinGen gene-disease validity | `https://search.clinicalgenome.org/kb/gene-validity/download` | CSV, 1.1 MB, 4 preamble lines; parse with the `csv` module. Definitive / Strong / Moderate / Limited. |
| GenCC | `https://search.thegencc.org/download/action/submissions-export-tsv` | 27 MB TSV aggregating ClinGen, Orphanet, PanelApp and labs |
| HPO (JAX) | `https://ontology.jax.org/api/hp/search?q=<phenotype>`, `https://ontology.jax.org/api/network/annotation/HP:<id>` | Phenotype to genes. One common term returned hundreds of genes: far too broad to screen with. Use it to find panels, not as a panel. |
| Monarch | `https://api-v3.monarchinitiative.org/v3/api/search?q=...`, `.../association?object=MONDO:...&category=biolink:CausalGeneToDiseaseAssociation` | disease to causal genes |
| Orphanet | `https://api.orphacode.org/EN/ClinicalEntity/orphacode/<code>/Name` with any `apiKey` header | the website itself blocks automated access |

## Pharmacogenomics and drugs

| Service | Endpoint | Notes |
|---|---|---|
| CPIC | `https://api.cpicpgx.org/v1/` (PostgREST): `pair_view`, `recommendation_view`, `allele`, `allele_definition`, `allele_location_value`, `sequence_location`, `diplotype`, `gene_result` | Filters look like `?genesymbol=eq.CYP2C19`. Variant alleles are on the GRCh38 plus strand. Guideline pages now live on clinpgx.org. |
| ClinPGx (was PharmGKB) | `https://api.clinpgx.org/v1/data/gene?symbol=CYP2C19&view=base`, `.../clinicalAnnotation?location.fingerprint=rs4244285&view=min` | 2 requests a second. **`api.pharmgkb.org` no longer resolves.** DPWG guideline annotations are here (untested). |
| PharmVar | | API now needs an account key (401). Not used; CPIC carries the definitions. |
| openFDA | `https://api.fda.gov/drug/label.json?search=openfda.generic_name:"sertraline"&sort=effective_time:desc`, `drug/event.json` (FAERS) | 240 requests a minute, 1,000 a day without a key. Sections are arrays of strings. Many labels per drug (every repackager). |
| DailyMed | `https://dailymed.nlm.nih.gov/dailymed/services/v2/spls.json?drug_name=...`, `.../spls/{setid}.xml` | the full current label as XML |
| RxNorm / RxClass | `https://rxnav.nlm.nih.gov/REST/rxcui.json?name=...&search=2`, `.../rxclass/class/byDrugName.json?drugName=...&relaSource=ATC` | US names only. **The interaction API (`/REST/interaction/...`) was discontinued on 2 January 2024 and returns 404; there is no replacement.** |
| Health Canada DPD | `https://health-products.canada.ca/api/drug/drugproduct/?lang=en&type=json&brandname=...` (or `&din=`), `activeingredient/?id={drug_code}`, `therapeuticclass/?id={drug_code}` | The product monograph PDF link is only on `https://health-products.canada.ca/dpd-bdpp/info?lang=eng&code={drug_code}`. |
| NIH supplement labels (DSLD) | `https://api.ods.od.nih.gov/dsld/v9/search-filter?q=magnesium` | What a supplement product contains. The ODS fact sheets themselves are blocked (403). |
| PubChem | `https://pubchem.ncbi.nlm.nih.gov/rest/pug_view/data/compound/{cid}/JSON?heading=Metabolism%2FMetabolites` | sourced statements on metabolism (which CYP enzymes) |

Literature APIs are in the `health-research` skill.
