---
title: Every Store That Accepted SNAP, 2006–2026
subtitle: An interactive map of all 674,429 retailers USDA authorized to accept food stamps over twenty years — by store type, by chain, and by the year each one arrived or left.
slug: snap-retailer-map
prismic_id: aoOeoxIAACwAxLGU
date: 2026-08-17
updated: 2026-12-28
hero: images/v2/snap-retailer-map-hero-1680x1080.png
hero_alt: White cover. Text on the left reads: Data story. Every store that accepted SNAP. An interactive map, 2006 to 2026. On the right, a dot map of the lower 48 states on December 17, 2026. Chains are blue, independent stores orange and unknown owners gray. The dots are densest east of the Mississippi and along the coasts, and sparse across the interior West.
meta_title: SNAP Retailer Map: 674,429 Stores, 2006–2026
description: An interactive map of every store USDA authorized to accept SNAP from 2006 to 2026: 674,429 retailers by type, chain, and year. Free, sourced, reproducible.
keywords: SNAP retailers, food stamp map, USDA SNAP data, food access, grocery store closures, dollar stores
schema_type: article
keep_schema: true
drop_cap: false
heading_spacer: none
caption_spacer: none
dividers: false
---

# Every Store That Accepted SNAP, 2006–2026

::: blurb Updated, December 28, 2026
The map now ends on USDA's live list of SNAP stores from December 17, 2026. We also corrected the number of stores that never appear on the map because they opened and closed between two December 31sts. It is 14,521 (2.2%), not 45,704 (7.0%). The larger figure also counted 31,135 stores that left SNAP before the map's first step, December 31, 2006.
:::

::: spacer 20px

::: html-full 1200px
<iframe                                                                                                                                                                    
    src="https://data4thepeople.github.io/SNAP_Locations/dist/snap-map-v2.html"                                                                                                 
    title="SNAP Retailers, 2006–2026"                                                                                                                                        
    width="100%"                                                                                                                                                             
    height="1200"                                                                                                                                                            
    style="width:100%;height:1200px;border:0;display:block"                                                                                                                  
    loading="lazy"                                                                                                                                                           
    allow="fullscreen"                                                                                                                                                       
    allowfullscreen></iframe>
:::

::: divider

# How this map was built

::: spacer 10px

*A short version. Everything here is reproducible, and the full detail is linked at the end.*

::: spacer 20px

::: blurb Where the data comes from
- **USDA's SNAP Retailer Locator Historical Data**, covering 2006–2025.
- **USDA's live list of SNAP stores**, saved December 17, 2026. It is the list behind USDA's online store locator. It shows every store authorized that day, with no dates.
- It is a public file. USDA lists every store it has authorized to accept SNAP, with an address and the dates the authorization started and ended.
- We add nothing to it. Every dot on the map is a row USDA published.
:::

::: spacer 20px

::: blurb What one dot means
- A store that was **authorized on 31 December** of the year you have selected.
- Move the year slider and the map redraws for that date.
- **The last step is different.** It shows the stores on USDA's live list on December 17, 2026, not a December 31.
- **An authorization is not a storefront.** When a record ends, the store may have closed — or it may still be open and simply stopped taking EBT. The file cannot tell those apart, and neither can we.
- Because we use one date a year, **14,521 stores (2.2%) never appear at all**. They opened and closed between two 31 Decembers.
:::

::: spacer 20px

::: blurb How the file was cleaned
- 703,441 rows became **661,456 stores**. 37,941 stores hold more than one authorization, because authorizations lapse and restart. Counting rows instead of stores would double-count them.
- We check every location against the borders of the US, its states and its territories. Three kinds of store fall out: 4,542 with no coordinates at all, 40 placed outside the country, and 6 whose coordinates disagree with their own listed state.
- **656,868 stores** have a location good enough to map. Of those, **611,212** appear on at least one year.
- The December 17, 2026 step adds **12,973 stores** that are on the live list but not in the historical file. They are new to SNAP since the end of 2025 or missing from that file for other reasons. Some carry broader store types, shown as "size not given" or "type not given." The step leaves out Restaurant Meals Program sites and farmers' market entries the historical file has never carried.
:::

::: spacer 20px

::: blurb The three ways a store is labelled
- **Store format** — USDA's own category, 18 of them, from supermarket to farmers' market. USDA assigns it and it never changes within a record.
- **Retailer** — we match store names to **289 chains** using a hand-checked list, and group those into 13 parent companies. Matching is on whole words, so "Giant" never matches inside "Giants Deli".
- **Owner** — chain, independent, or unknown: 192,307 / 341,325 / 123,236. A gas-station brand on the sign counts as **unknown**, not a chain, because a fuel brand is a supply contract and says nothing about who owns the store.
:::

::: spacer 20px

::: blurb How we check our own work
- The map is rebuilt from the database on every run, and the code refuses to write it unless the counts match the database for all 20 years.
- Store arrivals and departures have to add up exactly, every year, with nothing left over.
- Where a claim depends on stores really closing, we test it against a source outside this file — a company's own reported store count, or the Census Bureau's count of business locations, which counts a store whether or not it takes EBT.
:::

::: spacer 20px

::: blurb What this data cannot tell you
- Nothing about **prices, sales, floor space, or what is on the shelves**. A dollar store and a supermarket each count as one dot.
- Nothing about **how much SNAP money any store takes in**. A 2019 Supreme Court case put those figures beyond public reach.
- Nothing about **whether anyone has a car**, which is often what decides if a store two towns over is reachable at all.
:::

::: spacer 20px

::: blurb The long version
Every figure, the pipeline that builds the map, the brand list, and the checks that have to pass before anything is published are all public:

**[github.com/Data4ThePeople/SNAP_Locations](https://github.com/Data4ThePeople/SNAP_Locations)**
:::
