export type Facilities = { medicalAid: boolean; wheelchairAccessible: boolean; drinkingWater: boolean; sanitation: boolean };
export type Resources = { foodServings: number; waterLitres: number; blankets: number };
export type Shelter = { shelterId: string; name: string; latitude: number; longitude: number; totalCapacity: number; occupied: number; availableCapacity: number; status: "OPEN" | "FULL" | "CLOSED"; facilities: Facilities; resources: Resources; verified: boolean; lastUpdated: string; ageHours: number; stale: boolean; version: number };
export type Who = "general" | "women" | "family" | "children";
/** A real DUSIB night shelter. Beds are forecasts; null means the shelter has not reported recently. */
export type NightShelter = { code: string; name: string; type: string | null; purpose: string; lat: number; lon: number; approximate: boolean; capacity: number | null; bedsLikely: number | null; bedsExpected: number | null; reportedAt: string | null; old: boolean };
export type NightSearch = { night: string | null; updatedAt: string | null; withoutLocation: number; shelters: NightShelter[]; matches: { code: string; distanceKm: number; likely: boolean }[] };
export type NightGroup = { name: string; shelters: number; reporting: number; capacity: number; occupied: number; bedsExpected: number; nearlyFull: number };
export type OverviewShelter = { code: string; name: string; district: string; purpose: string; type: string | null; capacity: number; occupied: number | null; bedsExpected: number | null; lastNight: string | null; old: boolean; nearlyFull: boolean; overCapacity: boolean };
export type NightOverview = { night: string | null; updatedAt: string | null; total: { shelters: number; reporting: number; capacity: number; occupied: number; bedsExpected: number; nearlyFull: number; overCapacity: number; bedsUnknown: number }; districts: NightGroup[]; purposes: NightGroup[]; full: OverviewShelter[]; silent: OverviewShelter[] };
