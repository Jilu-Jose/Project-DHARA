// Single place for site-wide constants. Nothing here is invented operational data.
export const SITE = {
  name: 'DHARA',
  tagline: 'Flash-flood early warning for the Beas basin',
  fullName: 'Detection of Hydrological Anomalies and Rapid Assessment',
  project: 'DHARA - Smart India Hackathon 2026 project',
  institution: 'Lovely Professional University (LPU)',
  hackathon: 'Smart India Hackathon 2026',
  // Only the national emergency number is hard-coded. Add state / district numbers here
  // (or inject at build time) once they are verified by the deploying authority.
  emergency: {
    national: { label: 'National emergency number', number: '112' },
    extras: [] as { label: string; number: string }[],
  },
  contact: { email: 'contact@example.org', note: 'Placeholder - replace with the project contact address.' },
  links: {
    repo: '',
  },
};
