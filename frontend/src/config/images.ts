// Every landing-page image is driven from here. To use real photographs, drop files into
// /public/images (or any URL) and change the paths below - no component changes needed.
export interface ImageSpec { src: string; alt: string; caption?: string }

export const IMAGES = {
  hero: { src: '/images/hero-valley.svg', alt: 'Illustration of a misty Himalayan river valley under monsoon cloud' } as ImageSpec,
  problem: { src: '/images/problem-flood.svg', alt: 'Illustration of a swollen mountain river undercutting a road and bridge', caption: 'Illustration - mountain rivers rise within hours of intense rain.' } as ImageSpec,
  steps: {
    observe: { src: '/images/satellite-radar.svg', alt: 'Satellite and radar observing a monsoon cloud' } as ImageSpec,
  },
  gallery: [
    { src: '/images/gallery-catchment.svg', alt: 'Upper catchment ridgelines in mist', caption: 'Upper catchments' },
    { src: '/images/gallery-dam.svg', alt: 'A dam across a river gorge', caption: 'Dams and reservoirs' },
    { src: '/images/gallery-rain.svg', alt: 'Monsoon rain over a valley', caption: 'Monsoon rainfall' },
  ] as ImageSpec[],
  cta: { src: '/images/cta-ridges.svg', alt: '' } as ImageSpec,
};
