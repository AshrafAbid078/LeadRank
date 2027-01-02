const fields: Record<string, string> = {
  pdays: "Days since last contact",
  previous: "Previous contacts",
  poutcome: "Previous campaign outcome",
  job: "Job category",
  education: "Education",
  default: "Credit default",
  housing: "Housing loan",
  loan: "Personal loan",
  probability: "Estimated subscription chance",
};

export function modelFieldName(field: string) {
  return fields[field] ?? field;
}
