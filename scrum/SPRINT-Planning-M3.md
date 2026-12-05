# Sprint Planning M3

## Sprint Information

- **Sprint / Milestone:** Milestone 3 (M3) — System Completion, Reliability & Release
- **Planning meeting date:** Monday, November 30, 2026 (reference date for this simulated planning draft).
- **Facilitator:** Allan Zhang.

### Team Members

- [ ] Lucas Liu
- [ ] Allan Zhang
- [ ] Xingyu Tang

---

## 1. Sprint Goal

> What should the team have working by the end of this sprint?

**Sprint Goal:**

Complete the workflow from browsing restaurants and adding items to the cart
through checkout, delivery, and reporting. Preserve earlier features, enforce
role and status rules, and verify recovery from failed writes.

---

## 2. Sprint Backlog

Select the user stories that the team commits to working on during this sprint.

| User Story | Description | Priority | Primary Owner | Dependencies |
|---|---|---|---|---|
| #86–#87, #111–#115 | Account roles, typed demo sign-in, restaurant order table, delivery creation, driver assignment, dispatch, completion, and customer tracking. | High | Lucas Liu | Order states and checkout snapshots |
| #98–#103 | Checkout validation, totals, rollback, order snapshots, history, state changes, and cancellation. | High | Xingyu Tang | Active customer, cart, and current menu |
| #120–#124 and M2 cart regression | Verify restaurant and menu workflows, cart rules and totals, report calculations, and report tables. | High | Allan Zhang | Current menu and persisted orders |


---

## 3. Task Decomposition

Break larger user stories into smaller tasks that can be implemented, reviewed, and tested.

### User Stories #86–#87 and #111–#115 — Accounts and Delivery

- [ ] Verify public signup for customers, restaurant owners, and administrators. Check the three demo accounts through the regular sign-in form.
- [ ] Add a restaurant-scoped order table showing order status, delivery status, and the next valid action. Allow owners to manage their assigned restaurants and administrators to manage all restaurants.
- [ ] Verify that ready orders can receive a delivery, driver assignment uses a name, and dispatch requires a driver. Save both order and delivery statuses together on dispatch and completion.
- [ ] Tests — Check cross-restaurant access, invalid transitions, failed writes, and customer tracking.
- [ ] Documentation / API updates — Record delivery permissions, demo sign-in, and the order-table route.

### User Stories #98–#103 — Checkout and Order Lifecycle

- [ ] Validate the customer, delivery address, cart, restaurant, and menu items. Recalculate totals from current menu prices.
- [ ] Save the order before clearing the cart. Verify rollback and retry behavior when clearing the cart fails.
- [ ] Preserve checkout details in order history. Allow customers to cancel their own placed or confirmed orders and reject invalid state changes.
- [ ] Tests — Cover an empty cart, unavailable items, price and address changes, failed writes, and cancellation.
- [ ] Documentation / API updates — Describe checkout recovery, order history, and cancellation rules.

### User Stories #120–#124 and M2 Cart Regression — Cart, Menu, and Reporting

- [ ] Verify discovery, menu browsing, authorized menu edits, and cart add, edit, remove, clear, view, and total operations.
- [ ] Verify single-restaurant cart rules and current prices. Keep missing menu items visible for removal.
- [ ] Calculate revenue, item rankings, and order counts from saved orders. Verify report scope for owners and administrators.
- [ ] Tests — Cover refreshed totals, empty reports, tie ordering, and report permissions.
- [ ] Documentation / API updates — Document report rules, tie ordering, and access.

---

## 4. Dependencies and Integration

Identify work that depends on another team member, subsystem, or component.

| Dependency | Related User Stories | Who is Responsible? | Planned Resolution |
|---|---|---|---|
| Account roles and restaurant ownership | #86–#87, #101–#103, #111–#115 | Lucas and Xingyu | Use the same access rules for listing orders and changing their status. |
| Current menu and active cart | #98–#100 and M2 cart regression | Allan and Xingyu | Verify checkout behavior after a price or availability change. |
| Order snapshots, delivery completion, and reporting | #98–#103, #111–#115, #120–#124 | All team members | Complete an order and verify its original details, delivery status, and report totals. |

### Integration Plan

Use feature branches and teammate-reviewed pull requests into `M3-Dev`. Each
member leads one slice and reviews a teammate's work. Rebalance integration and
test work if the slices differ in effort. Run the full suite and check the five
M3 workflows after integration.

---

## 5. Risks and Potential Blockers

Identify anything that could prevent the team from achieving the sprint goal.

| Risk / Blocker | Impact | Planned Action | Owner |
|---|---|---|---|
| A demo account is missing or the order table shows another restaurant's orders | Staff cannot sign in or see the correct orders. | Verify all three typed logins and test the table with two restaurants. | Lucas Liu |
| Checkout only partly saves | A retry could create a duplicate order. | Simulate cart-clear failure and verify rollback, preserved cart, and retry. | Xingyu Tang |
| Cart or report calculations use the wrong source data | Totals or historical reports may be inaccurate. | Check cart totals against current prices and reports against saved orders. | Allan Zhang |

---

## 6. Definition of Done

For work to be considered **DONE**, the team agrees that it must satisfy the following:

- [ ] Requirements/acceptance criteria are satisfied.
- [ ] Business logic is implemented in the appropriate service layer.
- [ ] Persistence is handled through the repository layer.
- [ ] Appropriate unit tests are included.
- [ ] Appropriate integration/API tests are included.
- [ ] Tests pass.
- [ ] Code has been reviewed by at least one teammate.
- [ ] Review feedback has been addressed.
- [ ] Documentation has been updated where necessary.
- [ ] The change is integrated into the team's working version.
- [ ] No known critical defects remain.

---

## 7. Sprint Commitment

Before ending the meeting, each team member should confirm their understanding of the sprint plan.

| Team Member | Initial Responsibilities | Confirmed |
|---|---|---|
| Lucas Liu | Account roles, demo sign-in, restaurant order table, and delivery. Review Allan's changes. | ☐ |
| Allan Zhang | Cart, menu regression checks, and reporting. Review Xingyu's changes. | ☐ |
| Xingyu Tang | Checkout, historical snapshots, and order lifecycle. Review Lucas's changes. | ☐ |

---
