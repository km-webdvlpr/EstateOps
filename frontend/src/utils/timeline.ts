type StageLike = {
  stage_code: string;
  stage_name: string;
  duration_days: number;
};

const EXPECTED_STAGE_DAYS: Record<string, number> = {
  INTAKE: 7,
  DEATH_REG: 7,
  EXEC_APPT: 21,
  DOCS_SUB: 21,
  DOC_COLLECTION: 21,
  DOC_VERIFICATION: 14,
  MASTER_REVIEW: 45,
  ASSET_VAL: 21,
  LIQUIDATION: 30,
  DISTRIBUTION: 30,
  FINALISATION: 14,
  FINALIZATION: 14,
  CLOSURE: 14,
  CLOSE: 14,
};

export function expectedDaysForStage(stageCode: string, stageName: string): number {
  const code = stageCode.trim().toUpperCase();
  if (EXPECTED_STAGE_DAYS[code]) return EXPECTED_STAGE_DAYS[code];

  const name = stageName.trim().toUpperCase();
  if (name.includes("MASTER")) return EXPECTED_STAGE_DAYS.MASTER_REVIEW;
  if (name.includes("DOCUMENT")) return EXPECTED_STAGE_DAYS.DOC_COLLECTION;
  if (name.includes("FINAL") || name.includes("CLOSE")) return EXPECTED_STAGE_DAYS.CLOSURE;
  return 21;
}

export function stageDelayDays(stage: StageLike): number {
  return Math.max(stage.duration_days - expectedDaysForStage(stage.stage_code, stage.stage_name), 0);
}

export function stageActionSummary(stageCode: string, stageName: string): string {
  const key = `${stageCode} ${stageName}`.toLowerCase();
  if (key.includes("intake")) return "Executor is opening the file and confirming family details.";
  if (key.includes("death") || key.includes("reg")) return "Executor is verifying death registration and legal records.";
  if (key.includes("appoint")) return "Executor appointment is being processed and validated.";
  if (key.includes("doc")) return "Executor is collecting and submitting required documents.";
  if (key.includes("master")) return "Masters Office is reviewing this matter and may request clarifications.";
  if (key.includes("asset") || key.includes("inventory")) return "Executor is valuing estate assets and preparing inventory.";
  if (key.includes("liquidation")) return "Executor is settling liabilities and preparing account statements.";
  if (key.includes("distribution")) return "Executor is preparing distributions to beneficiaries.";
  if (key.includes("final") || key.includes("close")) return "Executor is finalizing approvals and closing the matter.";
  return "Executor is progressing the matter through the next legal step.";
}
