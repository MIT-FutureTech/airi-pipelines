import { type MouseEvent, useSyncExternalStore } from "react";
import { TAXONOMIES } from "@/lib/codes";
import type { Taxonomy } from "@/lib/types";

export type Route =
  | { name: "table" }
  | { name: "classes"; taxonomy: Taxonomy }
  | {
      name: "class";
      taxonomy: Taxonomy;
      codeSlug: string;
      companyId: string | null;
    };

export type HistoryChange = "push" | "replace";

const TAXONOMY_PATHS: Record<Taxonomy, string> = {
  Domain: "domains",
  Instrument: "instruments",
  Practice: "practices",
};

export function useRoute(): Route {
  return parseRoute(useSyncExternalStore(subscribe, getSnapshot));
}

export function navigate(route: Route, change: HistoryChange): void {
  const isNewPage =
    pagePath(route) !== pagePath(parseRoute(window.location.href));
  if (change === "push") {
    window.history.pushState(null, "", formatRoute(route));
  } else {
    window.history.replaceState(null, "", formatRoute(route));
  }
  if (isNewPage) {
    window.scrollTo(0, 0);
  }
  for (const listener of listeners) {
    listener();
  }
}

// A class's page stays the same page whichever of its companies is open.
export function pagePath(route: Route): string {
  return formatRoute(
    route.name === "class" ? { ...route, companyId: null } : route,
  );
}

export interface LinkProps {
  href: string;
  onClick: (event: MouseEvent<HTMLElement>) => void;
}

// Lets the browser handle a click that opens a new tab or window.
export function linkTo(route: Route): LinkProps {
  return {
    href: formatRoute(route),
    onClick: (event) => {
      if (
        event.button !== 0 ||
        event.metaKey ||
        event.ctrlKey ||
        event.shiftKey ||
        event.altKey
      ) {
        return;
      }
      event.preventDefault();
      navigate(route, "push");
    },
  };
}

const listeners = new Set<() => void>();

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  window.addEventListener("popstate", listener);
  return () => {
    listeners.delete(listener);
    window.removeEventListener("popstate", listener);
  };
}

function getSnapshot(): string {
  return window.location.href;
}

export function parseRoute(href: string): Route {
  const segments = new URL(href).pathname
    .split("/")
    .filter((segment) => segment !== "");
  const [first, codeSlug, companyId] = segments.map(decodeURIComponent);
  if (first === "table" && segments.length === 1) {
    return { name: "table" };
  }
  const taxonomy = TAXONOMIES.find(
    (candidate) => TAXONOMY_PATHS[candidate] === first,
  );
  if (taxonomy === undefined || segments.length > 3) {
    return { name: "classes", taxonomy: "Practice" };
  }
  if (codeSlug === undefined) {
    return { name: "classes", taxonomy };
  }
  return { name: "class", taxonomy, codeSlug, companyId: companyId ?? null };
}

export function formatRoute(route: Route): string {
  switch (route.name) {
    case "table":
      return "/table";
    case "classes":
      return `/${TAXONOMY_PATHS[route.taxonomy]}`;
    case "class": {
      const classPath = `/${TAXONOMY_PATHS[route.taxonomy]}/${encodeURIComponent(route.codeSlug)}`;
      return route.companyId === null
        ? classPath
        : `${classPath}/${encodeURIComponent(route.companyId)}`;
    }
  }
}
