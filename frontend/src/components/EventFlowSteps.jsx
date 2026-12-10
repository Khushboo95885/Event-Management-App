const steps = ["Event details", "Landing page", "Publish"];

export default function EventFlowSteps({ activeStep }) {
  return <ol className="event-flow-steps" aria-label="Event setup progress">
    {steps.map((label, index) => {
      const step = index + 1;
      return <li className={step === activeStep ? "is-current" : step < activeStep ? "is-complete" : ""} aria-current={step === activeStep ? "step" : undefined} key={label}>
        <span>{step < activeStep ? "✓" : step}</span>{label}
      </li>;
    })}
  </ol>;
}
