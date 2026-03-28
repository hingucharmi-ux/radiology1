import type { TemplateField } from "../api/types";

export function normalizeStructure(structure: unknown): TemplateField[] {
  if (Array.isArray(structure)) {
    return structure.filter(
      (x): x is TemplateField =>
        typeof x === "object" &&
        x !== null &&
        "name" in x &&
        typeof (x as TemplateField).name === "string"
    );
  }
  if (
    structure &&
    typeof structure === "object" &&
    "fields" in structure &&
    Array.isArray((structure as { fields: unknown }).fields)
  ) {
    return normalizeStructure((structure as { fields: unknown }).fields);
  }
  return [];
}
