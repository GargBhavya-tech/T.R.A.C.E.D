const base = { width: 18, height: 18, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.6, strokeLinecap: "round", strokeLinejoin: "round" };

export const IconFeed = (p) => (
  <svg {...base} {...p}><rect x="2" y="6" width="14" height="12" rx="1.5" /><path d="M16 10.5 22 7v10l-6-3.5" /></svg>
);
export const IconZone = (p) => (
  <svg {...base} {...p}><path d="M4 8 12 3l8 5-3 11H7Z" /><circle cx="4" cy="8" r="1.4" fill="currentColor" stroke="none" /><circle cx="12" cy="3" r="1.4" fill="currentColor" stroke="none" /><circle cx="20" cy="8" r="1.4" fill="currentColor" stroke="none" /></svg>
);
export const IconSliders = (p) => (
  <svg {...base} {...p}><line x1="4" y1="6" x2="20" y2="6" /><circle cx="9" cy="6" r="2.2" fill="var(--bg-panel)" /><line x1="4" y1="12" x2="20" y2="12" /><circle cx="16" cy="12" r="2.2" fill="var(--bg-panel)" /><line x1="4" y1="18" x2="20" y2="18" /><circle cx="12" cy="18" r="2.2" fill="var(--bg-panel)" /></svg>
);
export const IconTimeline = (p) => (
  <svg {...base} {...p}><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3.5 2" /></svg>
);
export const IconAlert = (p) => (
  <svg {...base} {...p}><path d="M12 3 2 20h20Z" /><line x1="12" y1="9" x2="12" y2="14" /><circle cx="12" cy="17" r="0.9" fill="currentColor" stroke="none" /></svg>
);
export const IconMap = (p) => (
  <svg {...base} {...p}><circle cx="6" cy="7" r="2.2" /><circle cx="18" cy="7" r="2.2" /><circle cx="12" cy="18" r="2.2" /><path d="M7.8 8.3 10.5 16M16.2 8.3 13.5 16M8.2 7h7.6" /></svg>
);
export const IconSuppression = (p) => (
  <svg {...base} {...p}><path d="M12 3 4 6v6c0 5 3.5 7.8 8 9 4.5-1.2 8-4 8-9V6Z" /><path d="M9 12l2 2 4-4" /></svg>
);
export const IconMetrics = (p) => (
  <svg {...base} {...p}><line x1="4" y1="20" x2="20" y2="20" /><rect x="6" y="13" width="3" height="7" /><rect x="12" y="9" width="3" height="11" /><rect x="18" y="5" width="3" height="15" /></svg>
);
export const IconLive = (p) => (
  <svg width="10" height="10" viewBox="0 0 10 10" {...p}><circle cx="5" cy="5" r="5" fill="currentColor" /></svg>
);
