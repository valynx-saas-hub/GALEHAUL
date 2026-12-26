type WorkflowStepsProps = {
  hasAnalysis: boolean;
  hasSelection: boolean;
};

const STEPS = [
  { id: "plan", label: "Plan trip" },
  { id: "compare", label: "Compare routes" },
  { id: "inspect", label: "Inspect risk" },
] as const;

export default function WorkflowSteps({ hasAnalysis, hasSelection }: WorkflowStepsProps) {
  const activeIndex = !hasAnalysis ? 0 : hasSelection ? 2 : 1;

  return (
    <ol className="workflow-steps" aria-label="Workflow">
      {STEPS.map((step, index) => (
        <li
          key={step.id}
          className={
            index < activeIndex
              ? "workflow-step is-done"
              : index === activeIndex
                ? "workflow-step is-current"
                : "workflow-step"
          }
          aria-current={index === activeIndex ? "step" : undefined}
        >
          <span className="workflow-step-index" aria-hidden="true">
            {index + 1}
          </span>
          <span className="workflow-step-label">{step.label}</span>
        </li>
      ))}
    </ol>
  );
}