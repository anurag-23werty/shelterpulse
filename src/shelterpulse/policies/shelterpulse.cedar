// ---------------- shelter eligibility ----------------
permit (principal in Role::"coordinator", action == Action::"assignShelter", resource);

forbid (principal, action == Action::"assignShelter", resource)
when { resource.purpose == "women" && context.has_adult_male };

forbid (principal, action == Action::"assignShelter", resource)
when { resource.purpose == "children" && context.adult_count > 0 };

forbid (principal, action == Action::"assignShelter", resource)
when { resource.purpose == "family" && !context.is_family };

// Drug rehabilitation, recovery and unclassified shelters are never a match for a rescue.
forbid (principal, action == Action::"assignShelter", resource)
when { resource.purpose == "other" };

// ---------------- data access ----------------
permit (principal in Role::"coordinator",
        action in [Action::"viewReport", Action::"updateAssignment"], resource);

permit (principal in Role::"field_team",
        action in [Action::"viewReport", Action::"updateAssignment"], resource)
when { resource.assigned_team == principal.team };

permit (principal in Role::"ngo_viewer", action == Action::"viewAggregates", resource);
