import { Link } from "react-router-dom";

const steps = ["Event details", "Landing page", "Registration form", "Ticket categories", "Publish and manage"];
const paths = ["edit", "page", "form", "tickets", "manage"];

export default function EventFlowSteps({ activeStep, eventId }) {
  return <ol className="event-flow-steps" aria-label="Event setup progress">
    {steps.map((label, index) => {
      const step = index + 1;
      return <li className={step === activeStep ? "is-current" : step < activeStep ? "is-complete" : ""} aria-current={step === activeStep ? "step" : undefined} key={label}>
        <span>{step < activeStep ? "✓" : step}</span>{eventId ? <Link to={`/events/${eventId}/${paths[index]}`}>{label}</Link> : label}
      </li>;
    })}
  </ol>;
}
