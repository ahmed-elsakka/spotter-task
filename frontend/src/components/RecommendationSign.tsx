import { duration, miles } from "../lib/format";
import type { Plan } from "../types";

/** The answer, set like an overhead highway sign. */
export function RecommendationSign({ plan }: { plan: Plan }) {
  const { recommendation, routes } = plan;
  const best = routes[0];
  return (
    <section className={`sign ${recommendation.can_travel ? "" : "sign-closed"}`} aria-label="Recommendation">
      <h2>{recommendation.headline}</h2>
      {recommendation.can_travel && (
        <p className="sign-facts">
          {best.via && <span>{best.via}</span>}
          <span>{duration(best.duration_s)}</span>
          <span>{miles(best.distance_miles)}</span>
        </p>
      )}
      {recommendation.reasons.map((reason) => (
        <p key={reason}>{reason}</p>
      ))}
    </section>
  );
}
