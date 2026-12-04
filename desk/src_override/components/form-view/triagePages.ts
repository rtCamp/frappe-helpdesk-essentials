// New file (no stock equivalent): routes and labels of the AI triage list and
// document pages, by doctype.
import { __ } from "@/translation";

export type TriageDoctype =
  | "HDX Triage Intent"
  | "HDX Triage Sub Intent"
  | "HDX Triage Sentiment";

export const TRIAGE_PAGES: Record<
  TriageDoctype,
  {
    label: string;
    list: string;
    route: string;
    param: string;
    newLabel: string;
    created: string;
    saved: string;
  }
> = {
  "HDX Triage Intent": {
    label: __("Intent"),
    list: "IntentList",
    route: "IntentDetail",
    param: "intentId",
    newLabel: __("New Intent"),
    created: __("Intent created"),
    saved: __("Intent saved"),
  },
  "HDX Triage Sub Intent": {
    label: __("Sub-intent"),
    list: "SubIntentList",
    route: "SubIntentDetail",
    param: "subIntentId",
    newLabel: __("New Sub-intent"),
    created: __("Sub-intent created"),
    saved: __("Sub-intent saved"),
  },
  "HDX Triage Sentiment": {
    label: __("Sentiment"),
    list: "SentimentList",
    route: "SentimentDetail",
    param: "sentimentId",
    newLabel: __("New Sentiment"),
    created: __("Sentiment created"),
    saved: __("Sentiment saved"),
  },
};
