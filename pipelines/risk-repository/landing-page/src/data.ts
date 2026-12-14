export interface PageDocument {
  id: number;
  ref: string;
  title: string;
  /** Short author list, such as "Critch & Russell" or "Weidinger et al." */
  authors: string;
  year: number;
  url: string | null;
}

/** A risk or a group of risks. A null coding field means it was not coded. */
export interface PageEntry {
  id: string;
  parent_id: string | null;
  document_id: number;
  name: string;
  description: string | null;
  is_risk: boolean;
  entity: string | null;
  intent: string | null;
  timing: string | null;
  domain_code: string | null;
  subdomain_code: string | null;
}

export interface CausalValue {
  name: string;
  description: string;
}

export interface CausalAxis {
  name: string;
  values: CausalValue[];
}

export interface Subdomain {
  code: string;
  name: string;
  description: string;
}

export interface Domain {
  code: string;
  name: string;
  subdomains: Subdomain[];
}

export interface PageData {
  documents: PageDocument[];
  entries: PageEntry[];
  causal_taxonomy: CausalAxis[];
  domain_taxonomy: Domain[];
}

const requests = new Map<string, Promise<PageData>>();

/** Fetch the page data once, however many widgets ask for it. */
export function loadPageData(url: string): Promise<PageData> {
  let request = requests.get(url);
  if (request === undefined) {
    request = fetch(url).then(async (response) => {
      if (!response.ok) {
        throw new Error(`Could not load ${url}: ${response.status}`);
      }
      return (await response.json()) as PageData;
    });
    requests.set(url, request);
  }
  return request;
}
