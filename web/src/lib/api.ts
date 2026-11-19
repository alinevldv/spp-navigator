// Typed access to the SPP Navigator API. Types come from api/openapi.json (npm run gen:api),
// so a change to the API that the front end does not follow fails the TypeScript build.
import createClient from "openapi-fetch";
import type { components, paths } from "./api-types";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
export const api = createClient<paths>({ baseUrl: API_URL });

export type Schemas = components["schemas"];
export type Portfolio = Schemas["Portfolio"];
export type PortfolioRow = Schemas["PortfolioRow"];
export type GroupResult = Schemas["GroupResult"];
export type WhyEntry = Schemas["WhyEntry"];
export type SupplyMap = Schemas["SupplyMap"];
export type MapSite = Schemas["MapSite"];
export type HistoryEvent = Schemas["HistoryEvent"];
export type SignoffStatus = Schemas["SignoffStatus"];
export type WhatIfResponse = Schemas["WhatIfResponse"];
export type Change = Schemas["Change"];

/** Turn an openapi-fetch result into data, or throw a readable error. */
export function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.error !== undefined || result.data === undefined) {
    const detail = (result.error as { detail?: unknown } | undefined)?.detail;
    const message =
      typeof detail === "string"
        ? detail
        : detail && typeof detail === "object" && "message" in detail
          ? String((detail as { message: string }).message)
          : `${result.response.status} ${result.response.statusText}`;
    throw new Error(message);
  }
  return result.data;
}
