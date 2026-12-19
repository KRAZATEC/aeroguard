export type Session = {
  session_id: string;
  scenario: string;
  drone_id: string;
  status: string;
  processing_mode: string;
  start_timestamp: string;
  metadata: { video?: string; rules: Rules };
};
export type Rules = {
  loiter_seconds: number;
  battery: number;
  tolerance: number;
  max_gap: number;
  max_speed: number;
  max_altitude: number;
  restricted: string[];
  monitored: string[];
  night_start: number;
  night_end: number;
  night_objects: string[];
  sample_seconds: number;
  confidence: number;
};
export type Config = {
  rules: Rules;
  provider: string;
  model?: string;
  detector: boolean;
  vision: boolean;
  scenarios: string[];
};
export type RecordMap = Record<string, number>;
export type Summary = {
  session_id: string;
  headline: string;
  frames: number;
  duration: number;
  objects: RecordMap;
  events: RecordMap;
  zones: RecordMap;
  severity: RecordMap;
  tracks: number;
  anomalies: number;
  open: number;
  first: string;
  last: string;
  failed: number;
  incidents: Alert[];
};
export type Frame = {
  frame_id: string;
  frame_number: number;
  zone_id: string;
  description: string;
  timestamp: string;
  media_path?: string;
  processing_status: string;
  objects: {
    object_class: string;
    bounding_box?: number[];
    confidence: number;
    attributes: Record<string, string>;
  }[];
  telemetry_reference?: string;
  event_ids: string[];
};
export type EventRow = {
  event_id: string;
  zone_id: string;
  start_timestamp: string;
  event_type: string;
  object_track_id?: string;
  description: string;
  severity: string;
  evidence_frame_ids: string[];
  source: string;
};
export type Alert = {
  alert_id: string;
  event_id: string;
  title: string;
  description: string;
  status: string;
  timestamp: string;
  rule_id: string;
  severity: string;
  evidence_frame_ids: string[];
  recommended_action: string;
};
export type Telemetry = {
  telemetry_id: string;
  latitude: number;
  longitude: number;
  altitude_m: number;
  speed_mps: number;
  heading_degrees: number;
  battery_percentage: number;
  flight_status: string;
  gps_quality: string;
};
export type Chat = {
  query_id: string;
  user_question: string;
  generated_response: string;
  retrieved_evidence: { frames: string[]; events: string[] };
  selected_tools: string[];
  planner: string;
};
export type Data = {
  session: Session;
  frames: Frame[];
  events: EventRow[];
  summary: Summary;
  alerts: Alert[];
  telemetry: Telemetry[];
  queries: Chat[];
  zones: Record<string, string>;
  settings: Config;
};
export type Actions = {
  run: (fn: () => Promise<unknown>) => void;
  select: (id: string) => void;
  open: (id: string) => void;
  launch: (scenario: string, interval: number) => void;
  busy: boolean;
};
export type Props = Data & Actions;
