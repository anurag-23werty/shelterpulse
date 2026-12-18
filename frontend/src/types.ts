export type Facilities = { medicalAid: boolean; wheelchairAccessible: boolean; drinkingWater: boolean; sanitation: boolean };
export type Resources = { foodServings: number; waterLitres: number; blankets: number };
export type Shelter = { shelterId: string; name: string; latitude: number; longitude: number; totalCapacity: number; occupied: number; availableCapacity: number; status: "OPEN" | "FULL" | "CLOSED"; facilities: Facilities; resources: Resources; verified: boolean; lastUpdated: string; ageHours: number; stale: boolean; version: number };
export type Recommendation = { shelter: Shelter; distanceKm: number; score: number; scoreBreakdown: Record<string, number>; reasons: string[] };
export type Alert = { shelterId: string; shelterName: string; resource: string; current: number; threshold: number; deficit: number; severity: "CRITICAL" | "WARNING" };
export type Needs = { familySize: number; latitude: number; longitude: number; requiredFacilities: string[] };
