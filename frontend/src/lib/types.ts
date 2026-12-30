export const CATEGORIES = ["movies", "tv", "songs", "books", "games", "actors"] as const;
export type Category = (typeof CATEGORIES)[number];

export interface CatalogItem {
  item_id: number;
  title: string;
  description: string;
  image_url: string | null;
  source_url: string | null;
  metadata: Record<string, unknown>;
}

/** One part of the memory and the sentence of the catalog text closest to it. */
export interface Evidence {
  said: string;
  found: string;
  /** Cosine similarity, 0 to 1. */
  closeness: number;
  /** The same word in both texts, as each spells it. */
  shared: { said: string; found: string }[];
}

/** The place an item had in each step of the search. Null: not among its results. */
export interface Ranks {
  meaning: number | null;
  words: number | null;
  close_reading: number;
}

export interface ResultItem extends CatalogItem {
  reason: string | null;
  /** Empty for titles outside the catalog and in answers stored by older versions. */
  evidence: Evidence[];
  /** Null for a title the search missed and the model named. */
  ranks: Ranks | null;
}

export interface SearchResponse {
  query: string;
  category: Category;
  search_id: number;
  results: ResultItem[];
  suggestion: { suspected_category: Category; message: string } | null;
  clarifying_question: string | null;
  /** The language model didn't answer, so these results come from search alone. */
  degraded: boolean;
  /** The English text that was searched, if the memory had to be translated. */
  translation: string | null;
  catalog_size: number;
}

/** A search a visitor typed before having an account. */
export interface PendingSearch {
  category: Category;
  query: string;
}

export interface SearchSummary {
  id: number;
  category: Category;
  query: string;
  created_at: string;
  top_title: string | null;
  top_image: string | null;
}

export interface SavedItem extends CatalogItem {
  category: Category;
}

export interface Collection {
  id: number;
  name: string;
  items: SavedItem[];
}

export interface DailyState {
  number: number;
  category: Category;
  /** Only the clues earned so far. */
  clues: string[];
  clues_total: number;
  guesses_used: number;
  guess_limit: number;
  solved: boolean;
  finished: boolean;
  /** Set only in the reply to a guess. */
  correct: boolean | null;
  /** Set only once the day is finished. */
  answer: { title: string; image_url: string | null; source_url: string | null } | null;
}

export interface Tokens {
  access_token: string;
  refresh_token: string;
}

export interface User {
  id: number;
  email: string;
}

export interface MapNode {
  id: number;
  title: string;
  category: Category;
  image_url: string | null;
  source_url: string | null;
  seen_count: number;
}

export interface MapResponse {
  nodes: MapNode[];
  /** Pairs of similar items. `weight` is their similarity, 0 to 1. */
  edges: { a: number; b: number; weight: number }[];
}

export interface UsageResponse {
  total_searches: number;
  searches_last_7d: number;
  grounded_searches: number;
  freeform_only_searches: number;
  upvotes: number;
  downvotes: number;
  by_category: { label: Category; count: number }[];
  top_queries: { label: string; count: number }[];
}
