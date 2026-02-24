type FiltersBarProps = {
  provinces: string[];
  stages: string[];
  province: string;
  stage: string;
  risk: "" | "low" | "medium" | "high";
  onProvinceChange: (value: string) => void;
  onStageChange: (value: string) => void;
  onRiskChange: (value: "" | "low" | "medium" | "high") => void;
  onClear: () => void;
};

export function FiltersBar({
  provinces,
  stages,
  province,
  stage,
  risk,
  onProvinceChange,
  onStageChange,
  onRiskChange,
  onClear,
}: FiltersBarProps) {
  return (
    <section className="filters-bar">
      <div>
        <label className="field-label">Province</label>
        <select value={province} onChange={(event) => onProvinceChange(event.target.value)}>
          <option value="">All provinces</option>
          {provinces.map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
      </div>
      <div>
        <label className="field-label">Stage</label>
        <select value={stage} onChange={(event) => onStageChange(event.target.value)}>
          <option value="">All stages</option>
          {stages.map((item) => (
            <option key={item} value={item}>
              {item}
            </option>
          ))}
        </select>
      </div>
      <div>
        <label className="field-label">Risk</label>
        <select value={risk} onChange={(event) => onRiskChange(event.target.value as "" | "low" | "medium" | "high")}>
          <option value="">All</option>
          <option value="high">High</option>
          <option value="medium">Medium</option>
          <option value="low">Low</option>
        </select>
      </div>
      <button type="button" className="filters-clear" onClick={onClear}>
        Clear Filters
      </button>
    </section>
  );
}

