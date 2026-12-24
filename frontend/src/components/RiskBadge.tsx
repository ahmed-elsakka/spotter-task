import { riskLabel } from "../lib/risk";
import type { RiskKey } from "../types";

export const RiskBadge = ({ risk }: { risk: RiskKey }) => (
  <span className={`badge badge-${risk}`}>{riskLabel[risk]}</span>
);
