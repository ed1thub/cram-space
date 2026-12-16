# BN332 Sprint 1 · T-02 comparative research and diagram review

**Project** Cram Space · Campus Study Room Booking System · G1_Mel  
**Task owner** Nur Siamul Hasan · **Review date** 5 December 2026 (Melbourne time)  
**Status** Complete. Team agreement recorded on 5 December 2026.

## Published booking policies and the Cram Space decisions

| Benchmark | What the library publishes | How it informs Cram Space |
| --- | --- | --- |
| RMIT University Library [1] | An unattended group study-room booking expires after 15 minutes. RMIT uses Resource Booker for reservations and describes a daily limit of two hours, subject to its stated conditions. | Supports using a 15-minute window to free an unused booking. The prototype uses fixed 60-minute slots under BR-01 and the exact check-in and release boundaries agreed under T-01. |
| UNSW Library [2], [3] | Its booking terms say a user forfeits a booking if they fail to take the space within 15 minutes. The group-room FAQ describes forfeiture and availability for others when someone is more than 15 minutes late. The guidance permits cancellation before the booking starts. | Supports allowing another student to use released capacity and allowing cancellation before the start. BR-03 and BR-06 define the prototype’s eligibility and history rules. UNSW’s wording leaves the precise minute-15 implementation to the team’s T-01 decision. |

The team agreed to require staff to confirm vacancy before releasing a no-show, record the staff actor, timestamp and reason, preserve the original booking and its release event, and create a new `Checked In` booking on the same slot for an eligible different student. The published policies support the no-show concept. The staff workflow, audit record and same-slot claim details are Cram Space decisions under BR-05 and BR-06.

### Agreed timing example for a 10:00–11:00 am slot

| Melbourne time | Cram Space behaviour |
| --- | --- |
| Before 10:00 am | An owner may cancel a `Reserved` booking. An owner can first check in at 10:00 am. |
| 10:00 am to just before 10:15 am | The owner can check in on a `Reserved` booking. Staff release opens at 10:15 am. |
| 10:15 am to just before 11:00 am | Owner check-in is closed. Staff can release a still-reserved booking after confirming vacancy. After release, a different eligible student can claim while the slot has no active booking. |
| 11:00 am onward | The slot has ended. Check-in, release and remaining-time claims are closed. |

## SRS diagram review

The 5 December review records team agreement as reported by Nur. The supplied SRS planning copy labels Figure 1 as the system context and Figure 2 as the use-case overview, with both actors participating in FR-04. UC-04 describes the actor-specific release and claim actions.

### Figure 1 · System context

The figure shows the correct two external actors, system boundary and two-way exchanges. Its short arrow labels can be made more specific with this mapping.

| Direction | Suggested label or meaning |
| --- | --- |
| Student → system | Availability queries and reservation, cancellation, check-in and claim requests |
| System → student | Room and slot availability, action results and the student’s own booking status |
| Campus staff → system | Room and slot changes and vacancy-confirmed release requests |
| System → campus staff | Room and reservation schedule and action results |

Both roles sign in and out. Shared availability excludes booking-holder identity under BR-07 and QR-02.

### Figure 2 · Use cases

The use-case overview places FR-04 across both actors. The accompanying UC-04 text assigns release to Staff and remaining-time claims to a different eligible Student.

| Actor | Use cases to confirm |
| --- | --- |
| Student | FR-01 find rooms, FR-02 manage own reservation, FR-03 check in to own reservation, FR-04 claim the remainder after a staff release, FR-06 sign in and out. |
| Campus staff | FR-04 release a still-reserved no-show after confirming vacancy, FR-05 manage rooms and eligible future slots, FR-06 sign in and out. |

Figure 2 remains a requirement-level overview. UC-04 and Figure 6 describe the separate actions and checks.

## Team confirmation

Nur confirmed on 5 December 2026 (Melbourne time) that the team agreed on the RMIT and UNSW comparison and SRS Figures 1 and 2. The comparison supports the 15-minute no-show rule. The agreed diagrams show student and staff exchanges and distinguish staff release from a different eligible student's remaining-time claim. Use this scope for the FR-03 and FR-04 activity diagrams and the T-06 design.

| Completion check | Progress |
| --- | --- |
| Verify the official RMIT and UNSW policies and map them to T-01 | Complete |
| Review the context and use-case coverage against the SRS | Complete for the current SRS figures and text |
| Review with Daksh and Gagan and confirm the current diagrams | Complete |

## Additional design precedents reviewed on 15 December 2026

- Victoria University Library uses one-hour group study-room slots and describes cancellation for students who are 20 minutes late. Its published slots support comparing fixed-hour availability. [VU Library booking guidance](https://www.vu.edu.au/library/use-the-library/study-room-laptop-specialist-pc-booking/)
- The University of Melbourne Library publishes example room capacities and provides DiBS guidance for browsing, cancelling and checking in. These are useful precedents for showing room capacity and putting booking actions near the reservation. [University of Melbourne Library booking guidance](https://library.unimelb.edu.au/services/book-a-room-or-computer/bookit)

Cram Space uses the agreed 15-minute boundary and a staff-confirmed, audited release. A different eligible student can claim only the remainder of the original slot.

## Sources

[1] RMIT University Library, “Study rooms and spaces.” [Online]. Available: https://www.rmit.edu.au/library/about-and-contacts/computers-and-study-spaces/study-rooms. Accessed: Dec. 5, 2026.  
[2] UNSW Library, “Book study spaces.” [Online]. Available: https://www.library.unsw.edu.au/using-the-library/study-space-bookings. Accessed: Dec. 5, 2026.  
[3] UNSW Library, “How do I book a group study room?” [Online]. Available: https://unswlibrary.libanswers.com/faq/272281. Accessed: Dec. 5, 2026.

Project sources are the supplied BN332 Study Room Booking SRS and the T-01 decision record. The RMIT, UNSW, Victoria University and University of Melbourne guidance linked above was rechecked on 17 December 2026 (Melbourne time).
