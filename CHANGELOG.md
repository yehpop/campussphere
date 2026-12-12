# Schema Evolution Log

Changes to the CampusSphere database since Lab 1 (Assignment 1) and Lab 2 (ER diagram).

| # | Found in | Problem | Fix in the final schema |
|---|---|---|---|
| 1 | Lab 2 review (grader question) | `Clubs.category` holds one value, so a club covering both Mathematics and Physics could not be described. Storing "Mathematics, Physics" in one cell would break 1NF. | New lookup table `Fields` and junction table `Club_Fields (club_id, field_id)` with composite PK. One row per club per field. |
| 2 | Lab 1, Appendix A | `trg_before_registration_insert` was printed incomplete: the capacity comparison, `END IF`s and `END$$` were missing, so BR-05 was not enforced. | Trigger completed: counts Active registrations and raises `BR-05: the event is full` when the count reaches `max_capacity`. |
| 3 | Lab 1, `Members` | The email CHECK was written `'%_@_%. %'` (a space after the dot), which rejects every real email address. | Corrected to `CHECK (email LIKE '%_@_%._%')`. |
| 4 | Lab 1, Table 2.11 | The relationship list showed 11 foreign keys; `Registrations.member_id → Members` ("submits") was missing. | Documented; all 12 original foreign keys (14 with `Club_Fields`) exist in the DDL and the ERD. |
| 5 | Lab 2, ERD | `Events → Event_Organizers` was drawn as mandatory 1..N, but a Draft event has no organizers and the database cannot enforce "at least one". | Changed to optional 0..N in the ERD. |
| 6 | Lab 2 | Reports only per event and per club. | New view `v_member_activity` (registrations, cancellations, attendance rate per member), computed live, no stored totals (Steve Conger rule). |
| 7 | Lab 3 | Past-semester data could not be loaded because the triggers (correctly) block registrations after the deadline. | `02_data_seed.sql` runs in a session-only import mode (`@cs_import_mode`); constraints stay enforced. |
| 8 | Lab 3 | Character set was not stated. | Database created with `utf8mb4` / `utf8mb4_0900_ai_ci` so Turkish characters are stored correctly. |
