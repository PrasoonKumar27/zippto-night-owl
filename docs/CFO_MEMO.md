# CFO Memo — Zippto Night Owl (00:00–04:00 IST)

**To:** CFO & Executive Leadership, Zippto  
**From:** Data Analytics  
**Date:** 26 December 2026  
**Subject:** Night Owl Decision — End Free Delivery, Keep Bengaluru & Mumbai, Consolidate Gurugram & Hyderabad  

---

## Decision

**Do NOT shut down Night Owl nationwide, and do NOT renew free night delivery.**  
Instead, execute a **three-part surgical optimization starting Week 17**:

1. **End the free night delivery waiver immediately** (restore the standard ₹25 delivery fee for all users).
2. **Keep all 4 night-enabled stores open in Bengaluru** and **optimize Mumbai** (keep running; trim from 4 to 3 stores or cap 03:00–04:00 AM if volume softens further).
3. **Pause or consolidate Gurugram and Hyderabad** from 4 night-enabled stores each down to **1–2 hub stores** until volume reaches **≥37 orders/store-night** (the ₹25-fee break-even threshold).

**Why:** Night Owl is losing **₹21.52 per order** (**−₹6.32 L over 8 weeks**), but the underlying business is *not* broken. At the standard ₹25 fee (control group), **Bengaluru (+₹10.58/order) and Mumbai (+₹4.31/order) are already contribution-margin positive**. Losses are concentrated in two places: the **₹25 free-delivery subsidy** (whose lift vanished by Week 16) and **underutilized fixed night store costs** (₹2,300/store-night) in Gurugram and Hyderabad.

---

## Three Pieces of Evidence

### 1. Fixed night store costs — not variable unit economics — drive the loss
Since launch (28 Sep – 22 Nov 2026; 29,343 night orders across 16 stores × 56 nights = 896 store-nights), night orders earn **+₹48.71/order before fixed store cost** (₹113.71 net revenue − ₹58.00 rider − ₹7.00 packaging). Adding the **₹20.61 L fixed night store cost (₹70.23/order)** flips blended margin to **−₹21.52/order**.  
Across the fleet we average **32.75 orders/store-night** vs **47.22 needed to break even** (blended) — or **37.20** once the ₹25 fee is restored.

### 2. Free delivery's "+14.85% lift" is a fading novelty effect that burns margin
The A/B test is cleanly randomized (SRM `p = 0.34`, city balance `p = 0.49`, pre-launch orders/user `p = 0.83`). While overall night orders/user rose **+14.85%** (0.7467 vs 0.6501, `p = 1.66e-10`), the weekly lift collapsed monotonically:
- **Week 9:** +36.6% (`p < 0.0001`) → **Week 12:** +14.4% → **Week 15:** +7.5% (`p = 0.062`, insignificant) → **Week 16:** **−0.03% (`p = 0.994`, gone)**.  
Meanwhile, free delivery caused **zero AOV lift** (₹475.54 vs ₹474.54, `p = 0.71`), slashed **variable CM/night order by −39.9%** (₹37.26 vs ₹61.99), and cut **variable CM per assigned user by −31.0%** (₹27.82 vs ₹40.30, `p = 5.5e-48`).

### 3. Two cities already work at full fee; two bleed cash — with no daytime halo
| City | Control CM/Order (₹25 fee) | Free-Delivery CM/Order | Orders/Store-Night (Blended) | 8-Wk Total CM |
|---|---:|---:|---:|---:|
| **Bengaluru** | **+₹10.58** | −₹12.72 | 44.96 | −₹0.18 L |
| **Mumbai** | **+₹4.31** | −₹20.78 | 40.06 | −₹0.84 L |
| **Gurugram** | −₹37.14 | −₹61.95 | 23.39 | −₹2.65 L |
| **Hyderabad** | −₹38.24 | −₹64.74 | 22.59 | −₹2.64 L |

Nor does Night Owl pay for itself in daytime habit: difference-in-differences shows **no significant daytime order lift** for night users (−0.053 orders/user, `p = 0.089`) or causally from free delivery (+0.039 orders/user, `p = 0.125`).

---

## Key Risks & Mitigations

| Risk | Mitigation |
|---|---|
| **Short-term churn / volume dip when restoring ₹25 fee** (especially among repeat users; night repeat rate is 85.7%) | Monitor Week 17–18 order density closely; offer targeted minimum-order free-delivery bundles (e.g., free delivery above ₹650, since break-even AOV at current volume is ₹573). |
| **Demand trend is already softening** (−51.6 night orders/week, `R² = 0.705`, forecast ~3,281/wk by Week 20) | Consolidate store-nights proactively rather than waiting; cutting 03:00–04:00 AM (only 10.1% of night orders) trims marginal hours without losing core 00:00–02:00 AM demand (71.8%). |
| **Higher night refund rate** (2.72% vs 1.81% day) could erode thin Bengaluru/Mumbai margins | Audit late-night picking/cold-chain quality; each 1 pp reduction in night refunds protects ~₹4.75/order of GMV. |
| **Competitor capture in Gurugram/Hyderabad** during hub consolidation | Re-evaluate hub utilization after 4 weeks; expand back to 3–4 stores only once sustained demand clears 40 orders/store-night. |
