# REFUAR frontend design

REFUAR uses a shared navy and slate palette. The public masthead and rescue sidebar use the same navy, while blue identifies actions and selected items in shelter services. Rescue uses amber for primary dispatch actions. Teal marks availability, amber marks cautions and stale information, and red calls out critical shortages.

| Role | Color |
| --- | --- |
| Masthead | #101D2E |
| Primary action | #21558A |
| Page background | #F4F6F8 |
| Cards and forms | #FFFFFF |
| Main text | #1D2939 |
| Secondary text | #47566B |
| Warning background and text | #FFF1D6 / #714607 |
| Critical background and text | #FAE5E3 / #982C2C |
| Keyboard focus | #2767A8 |

System sans-serif keeps typography available without downloading a font. Buttons and fields have visible focus indicators and a 44 px minimum height for primary controls. Statuses carry text labels, and selected shelters have a border as well as a color change.

- **Citizen finder** puts group size, required facilities, and available spaces next to the map on wide screens. The list comes first on mobile and carries the information needed to compare results.
- **Operator panel** pairs the update form with the shelter list. Capacity and supplies stay in the same editor so operators can review both before saving.
- **NGO dashboard** leads with open shelters, available spaces, and supply alerts. Each shortage shows its severity and deficit, with a relief summary alongside it.

The [American Red Cross shelter finder](https://www.redcross.org/get-help/disaster-relief-and-recovery-services/find-an-open-shelter.html) informed the pairing of selectable map markers and shelter details. The [U.S. Web Design System alert guidance](https://designsystem.digital.gov/components/alert/) informed the persistent demo notice and labeled warning and critical states.

## Preview for approval

From the repository root on Windows, run `npm.cmd --prefix frontend run dev -- --host 127.0.0.1`. The local demo uses `VITE_USE_MOCK=true` in `frontend/.env`. Review Find shelter, Operator, and NGO dashboard at desktop and phone widths.

## Rescue operations workspace

REFUAR also contains the coordinator workflow for rescue triage. The workspace is loaded on demand from the shared navigation. Its navy navigation, slate background, white panels, amber actions, teal availability and red critical states follow the ShelterPulse design brief. Inter is preferred with a system fallback. Shelter services share the navy and slate foundations and use blue for routine actions.

The rescue workspace uses Zustand for navigation, selection and queue filters. Request state stays with the workspace. The map loads separately. Set `VITE_RESCUE_API_URL` to the rescue backend URL for operational data, and use the applicable Cognito configuration. Synthetic records are shown only in mock mode and cannot create real assignments.

## Shared UI components

Shelter services and rescue operations share action buttons, status badges, and notices. Use blue for routine actions, an outline for secondary actions, and amber for dispatch actions. The case detail sheet uses Radix Dialog for modal semantics and keyboard interaction, styled with REFUAR tokens.

The component choices draw on [shadcn/ui's Sheet pattern](https://ui.shadcn.com/docs/components/radix/sheet) and [Refero's application patterns](https://refero.design/) for filterable tables and focused detail views.
