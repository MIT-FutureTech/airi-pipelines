import { type MouseEvent, useSyncExternalStore } from "react";
import { TAXONOMIES } from "@/lib/codes";
import type { Taxonomy } from "@/lib/types";

export type Route = { name: "table" } | { name: "classes"; taxonomy: Taxonomy };

const TAXONOMY_PATHS: Record<Taxonomy, string> = {
  Domain: "domains",
  Instrument: "instruments",
  Practice: "practices",
};

export function useRoute(): Route {
  return parseRoute(useSyncExternalStore(subscribe, getSnapshot));
}

export function navigate(route: Route): void {
  window.history.pushState(null, "", formatRoute(route));
  window.scrollTo(0, 0);
  for (const listener of listeners) {
    listener();
  }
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
      navigate(route);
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
  const [first] = segments;
  const taxonomy = TAXONOMIES.find(
    (candidate) => TAXONOMY_PATHS[candidate] === first,
  );
  if (taxonomy !== undefined) {
    return { name: "classes", taxonomy };
  }
  return { name: "table" };
}

export function formatRoute(route: Route): string {
  switch (route.name) {
    case "table":
      return "/table";
    case "classes":
      return `/${TAXONOMY_PATHS[route.taxonomy]}`;
  }
}
