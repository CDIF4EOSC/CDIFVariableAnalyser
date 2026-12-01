export interface MissingRange {
  lo: string;
  hi: string;
}

export interface Concept {
  uri: string;
  pref_label: string;
}

export interface Variable {
  name: string;
  label: string | null;
  format: string;
  type: string;
  measure: string;
  numeric: boolean;
  value_labels: Record<string, string>;
  missing: MissingRange[];
  default_role: string;
  unit_of_measure: string | null;
  concepts: Concept[];
  /** Variable functions (DDI-CDI InstanceVariable.function), e.g. ["Weight"]; empty for most substantive variables. */
  functions: string[];
}

export type EnrichKind = "unit" | "concept" | "role" | "function" | "measure";
export const ENRICH_KINDS: EnrichKind[] = ["unit", "concept", "role", "function", "measure"];

/** A pending AI suggestion for one variable; a key is absent when that kind was not requested. */
export interface Suggestion {
  unit_of_measure?: string | null;
  concepts?: Concept[];
  /** Comma-joined DDI-CDI role(s), e.g. "identifier" or "measure,attribute". */
  role?: string;
  /** Full replacement list; [] means "no function applies". */
  functions?: string[];
  /** Level of measurement: "nominal" | "ordinal" | "scale". */
  measure?: string;
}

export interface EnrichResponse {
  suggestions: { name: string; unit_of_measure?: string | null; concepts?: Concept[] | null; role?: string | null; functions?: string[] | null; measure?: string | null }[];
  errors: { name: string | null; kind: string; message: string }[];
}

/** A creator or the publisher, as the CDIF output credits them. */
export interface Agent {
  name: string;
  kind: "person" | "organization";
  identifier: string; // ORCID (person) or ROR (organisation)
  affiliation: string;
  affiliation_id: string; // ROR
  email: string;
  role: string; // contributors only: DataCite contributorType
}

export interface Grant {
  funder: string;
  funder_id: string; // ROR
  award: string;
  title: string;
}

export interface VocabularyTerm {
  code: string;
  label: string;
  uri: string;
}

export type Vocabularies = Record<"contributor_role", VocabularyTerm[]>;

/** Dataset-level description for the CDIF discovery profile; not in the data file. */
export interface DatasetInfo {
  title: string;
  description: string;
  identifier: string;
  url: string;
  content_url: string;
  record_id: string;
  version: string;
  license: string;
  language: string;
  keywords: string[];
  date_published: string;
  date_modified: string;
  creators: Agent[];
  publisher: Agent | null;
  contributors: Agent[];
  temporal_start: string;
  temporal_end: string;
  spatial: string[];
  funding: Grant[];
}

export interface FileInfo {
  file_id: string;
  filename: string;
  file_format: string;
  number_rows: number;
  number_variables: number;
  encoding: string | null;
  file_label: string | null;
  delimiter: string | null;
  sentinels_in_data: boolean;
  variables: Variable[];
  preview: Record<string, string>[];
  info: DatasetInfo;
  file_size: number | null;
  file_md5: string | null;
  /** Set for a metadata-only session opened from a document saved in QLever. */
  opened_from?: string | null;
  source_rows?: number | null;
}

export interface PreviewPage {
  columns: string[];
  rows: string[][];
  offset: number;
  total_rows: number;
}

export interface Options {
  includeRows: boolean;
  maxRows: number;
  allRows: boolean;
  includeStatistics: boolean;
  /** Which statistics land in the document; a subset of ALL_STAT_NAMES. */
  statistics: string[];
  apiKey: string;
}

/** Body of POST /output and POST /generate. */
export interface OutputBody {
  max_rows: number;
  process_all_rows: boolean;
  include_statistics?: boolean;
  /** Weight variable for the emitted statistics, or "auto"; null/undefined = unweighted. */
  statistics_weight?: string | null;
  /** Which statistics to emit; omitted = all of them. */
  statistics_include?: string[];
}

export interface Element {
  "@id": string;
  "@type": string;
  [key: string]: unknown;
}

/** What the download writes: DDI-CDI JSON-LD, or the same document converted to CDIF. */
export type OutputFormat = "ddicdi" | "cdif";

export interface JsonLdDoc {
  "@context": unknown;
  /** DDI-CDI only; a CDIF document lists its variables under schema:variableMeasured. */
  DDICDIModels?: Element[];
  [key: string]: unknown;
}

export type ChangeKind = "added" | "changed" | "removed" | "same";

export const ROLE_OPTIONS = [
  "measure",
  "identifier",
  "attribute",
  "measure,identifier",
  "measure,attribute",
  "identifier,attribute",
  "measure,identifier,attribute",
];

/** Vocabulary of the n8n function-enrichment workflow (DDI-CDI InstanceVariable.function). Other names are accepted by the API. */
export const FUNCTION_OPTIONS: { name: string; label: string; hint: string }[] = [
  { name: "UnitIdentifier", label: "Unit identifier", hint: "Identifies the unit (case) the data point describes: respondent id, household id, case number" },
  { name: "GeographicDimension", label: "Geographic dimension", hint: "Places the data point in a geography: country, region, NUTS code, municipality" },
  { name: "TemporalDimension", label: "Temporal dimension", hint: "Places the data point in time: reference year, survey round, wave, interview date" },
  { name: "Weight", label: "Weight", hint: "A weighting factor applied in analysis: design, post-stratification or population weight" },
  { name: "SamplingDesign", label: "Sampling design", hint: "Position of the unit in the sample design: PSU, stratum, cluster, replicate" },
];

export function functionLabel(name: string): string {
  const known = FUNCTION_OPTIONS.find((f) => f.name === name);
  return known ? known.label : name.replace(/([a-z])([A-Z])/g, "$1 $2");
}

export function sameFunctions(a: string[], b: string[]): boolean {
  return a.length === b.length && a.every((x, i) => x === b[i]);
}

export const MEASURE_OPTIONS = ["nominal", "ordinal", "scale", "unknown"];
export const TYPE_OPTIONS = ["double", "float", "int8", "int16", "int32", "string", "datetime", "boolean", "numeric"];

/** Like SPSS: only a non-integer numeric type takes decimal places; string, date, boolean and integer types are fixed at 0. */
export function typeHasDecimals(type: string): boolean {
  return type === "double" || type === "float" || type === "numeric";
}

export function roleLabel(role: string): string {
  return role
    .split(",")
    .map((r) => r.charAt(0).toUpperCase() + r.slice(1))
    .join(", ");
}

// -- statistics (qsv stats / qsv frequency); not part of the DDI-CDI output ----------

export type StatKind = "numeric" | "categorical" | "text" | "empty";

/** One statistic, named with its DDI-CDI SummaryStatisticType term. */
export interface SummaryStat {
  name: string;
  value: string;
}

export interface VariableStats {
  name: string;
  label: string | null;
  kind: StatKind;
  /** Storage type is numeric. Independent of `kind`: a labelled 0-10 scale is both. */
  numeric: boolean;
  qsv_type: string;
  valid_n: number;
  missing_n: number;
  cardinality: number | null;
  cardinality_capped: boolean;
  has_categories: boolean;
  is_weight: boolean;
  sentinel_codes: string[];
  stats: SummaryStat[];
}

export interface Statistics {
  file_id: string;
  total_rows: number;
  weight: string | null;
  weight_candidates: string[];
  /** True when user-missing codes are already out of the data (readstat imports). */
  excludes_sentinels: boolean;
  /** True when --everything was skipped because the file is large. */
  degraded: boolean;
  elapsed_ms: number;
  /** The statistics of a saved document (a session opened from QLever, no data). */
  saved?: boolean;
  variables: VariableStats[];
}

export interface Category {
  code: string;
  label: string | null;
  /** Float: weighted counts are fractional. */
  count: number;
  percent: number;
  rank: number;
  sentinel: boolean;
}

export interface CategoryStats {
  name: string;
  label: string | null;
  total_rows: number;
  valid_n: number;
  valid_n_substantive: number;
  missing_n: number;
  cardinality: number | null;
  all_unique: boolean;
  truncated: boolean;
  other_count: number;
  weight: string | null;
  categories: Category[];
}

const STAT_LABELS: Record<string, string> = {
  validCases: "Valid cases", invalidCases: "Missing cases", frequency: "Count", percentage: "Percentage",
  minimum: "Min", maximum: "Max", range: "Range", mean: "Mean", median: "Median",
  mode: "Mode", standardDeviation: "Std. dev.", variance: "Variance", sum: "Sum",
  standardErrorOfMean: "Std. error", coefficientOfVariation: "Coef. of variation",
  medianAbsoluteDeviation: "Median abs. dev.", firstQuartile: "Q1", thirdQuartile: "Q3",
  interquartileRange: "IQR", skewness: "Skewness", cardinality: "Distinct",
  negativeCount: "Negative", zeroCount: "Zero", positiveCount: "Positive",
  minimumLength: "Min length", maximumLength: "Max length", averageLength: "Avg. length",
};

export function statLabel(name: string): string {
  return STAT_LABELS[name] ?? name.replace(/([a-z])([A-Z])/g, "$1 $2");
}

/** The statistics a document can carry, grouped as the Output options box ticks them.
 *  Names are the DDI-CDI terms that land in Statistics.typeOfStatistic;
 *  the server validates them against the same vocabulary (GET /api/info -> statistics). */
export const STAT_GROUPS: { key: string; title: string; hint: string; names: string[] }[] = [
  {
    key: "counts",
    title: "Case counts",
    hint: "Per variable, next to the statistics qsv computes",
    names: ["validCases", "invalidCases"],
  },
  {
    key: "centre",
    title: "Centre and spread",
    hint: "Numeric variables",
    names: ["mean", "median", "mode", "standardDeviation", "variance", "minimum", "maximum", "range", "sum"],
  },
  {
    key: "shape",
    title: "Quartiles and shape",
    hint: "Skipped on large files, where qsv streams without them",
    names: [
      "firstQuartile", "thirdQuartile", "interquartileRange", "medianAbsoluteDeviation",
      "skewness", "coefficientOfVariation", "standardErrorOfMean",
    ],
  },
  {
    key: "tally",
    title: "Value counts",
    hint: "Distinct values, and how many are negative, zero or positive",
    names: ["cardinality", "negativeCount", "zeroCount", "positiveCount"],
  },
  {
    key: "text",
    title: "Text columns",
    hint: "String lengths, the only statistics a text variable gets",
    names: ["minimumLength", "maximumLength", "averageLength"],
  },
  {
    key: "frequencies",
    title: "Frequency distribution",
    hint: "One statistic per category of every categorical variable — the qsv frequency pass",
    names: ["frequency", "percentage"],
  },
];

export const ALL_STAT_NAMES: string[] = STAT_GROUPS.flatMap((g) => g.names);

/** Which statistics earn their own column in the overview grid. Mode, sum, the
 *  quartiles and the length statistics are detail-only: they are long, and the grid
 *  is already wide. */
export const STAT_COLUMNS = ["mean", "median", "standardDeviation", "minimum", "maximum"];

export function statValue(stats: SummaryStat[], name: string): string | null {
  return stats.find((s) => s.name === name)?.value ?? null;
}

/** qsv rounds the moments to 4 decimals but passes min/max through from the source,
 *  so a design weight arrives as "0.99586856365203". Trim it for the grid; the detail
 *  list keeps what qsv returned. */
export function trimStat(value: string, decimals = 4): string {
  const n = Number(value);
  if (!Number.isFinite(n) || !/^-?\d*\.?\d+(e[-+]?\d+)?$/i.test(value.trim())) return value;
  const rounded = Number(n.toFixed(decimals));
  return String(rounded);
}

// -- QLever store ----------------------------------------------------------------------

export interface ShaclResult {
  /** Required fields of the Dataset tab that are empty (title, licence, date modified). */
  missing_required: string[];
  checked: boolean;
  reason: string | null;
  shapes: string | null;
  violations: string[];
  violation_count: number;
  warnings: number;
  warning_messages: string[];
}

export interface QleverSaveResult {
  uuid: string;
  graph: string;
  dataset_iri: string;
  triples: number;
  saved_at: string;
  info: DatasetInfo;
  shacl: ShaclResult;
}

export interface QleverDocument {
  uuid: string;
  graph: string;
  title: string;
  dataset_iri: string | null;
  source_file: string | null;
  saved_at: string | null;
  saved_by: string | null;
  triples: number | null;
  /** "image", "image-collection" (opens as an image collection) or "dataset". */
  kind: string;
  /** An image collection: the UUIDs of its images. */
  parts: string[];
}

export type QleverFormat = "jsonld" | "turtle";

// -- image collections (CDIF for images) ----------------------------------------------

/** What the vision model proposed and the user has not yet accepted or rejected. */
export interface ImageSuggestion {
  title: string;
  description: string;
  keywords: string[];
}

export type ImageAiStatus = "pending" | "running" | "done" | "failed";

export interface ImageItem {
  id: string;
  filename: string;
  mime: string;
  width: number;
  height: number;
  size: number;
  md5: string;
  /** The image's own fields; empty ones inherit from the bundle. */
  info: DatasetInfo;
  /** What the CDIF is written from: own fields plus the bundle. */
  effective: DatasetInfo;
  ai_status: ImageAiStatus;
  ai_error: string;
  suggestion: ImageSuggestion | null;
  thumb_url: string;
  preview_url: string;
  /** False for an image opened from QLever: metadata only, no picture. */
  has_picture: boolean;
}

/** A collection saved to QLever: its catalog entry, and each image as its own document. */
export interface CollectionSaveResult {
  uuid: string;
  title: string;
  saved_at: string;
  images: ImageSaveResult[];
}

/** One image saved to QLever as its own document, or why it was not. */
export interface ImageSaveResult {
  id: string;
  filename: string;
  uuid: string;
  graph: string;
  dataset_iri: string;
  saved: boolean;
  error: string;
  triples: number;
  saved_at: string;
  shacl: ShaclResult | null;
}

export interface ImageCollection {
  id: string;
  bundle: DatasetInfo;
  images: ImageItem[];
  rejected: { filename: string; reason: string }[];
  max_images: number;
  ai_configured: boolean;
  /** Every image's uploaded file is kept: the RO-Crate can include the images. */
  full_crate: boolean;
}

/** The collection's CDIF record (cdifmetadata.json of the RO-Crate) against the
 * Discovery shapes and the CDIF manifest rules; missing_required lists what the package lacks. */
export interface PackageCheck {
  full_crate: boolean;
  shacl: ShaclResult;
}

export interface ImageCheck {
  id: string;
  filename: string;
  shacl: ShaclResult;
}
