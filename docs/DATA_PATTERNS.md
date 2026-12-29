# Synthetic data and planted patterns

All customers, accounts, devices and transactions are invented. Names are fictional. Amounts are in a single unnamed currency.

The patterns below were built on purpose so the demo has something to find. They are **indicators that may deserve review**, not evidence of fraud or money laundering. Real investigations need far more context (KYC, business purpose, history).

Size: 10 customers, 15 accounts, 8 devices, 28 transactions (`SENT_TO`), 15 `OWNS`, 11 `USES`.

## Customers and accounts

| Customer | Name | Risk | Accounts |
|---|---|---|---|
| C001 | Aarav Mehta | low | A001 savings, A002 current |
| C002 | Priya Nair | low | A003 savings |
| C003 | Rohan Kapoor | medium | A004 current, A005 business |
| C004 | Sneha Iyer | low | A006 savings |
| C005 | Vikram Rao | high | A007 business, A008 current |
| C006 | Ananya Das | medium | A009 savings |
| C007 | Karan Malhotra | high | A010 current |
| C008 | Meera Joshi | low | A011 savings |
| C009 | Arjun Reddy | medium | A012 business, A013 current |
| C010 | Divya Menon | low | A014 savings, A015 current |

## Planted patterns

| ID | Pattern | Where | Transactions |
|---|---|---|---|
| P1 | **Common intermediary (fan-in, fan-out).** Four unrelated customers each send about 4,700 to 4,950 to one business account within one hour. The account forwards 9,500 and 9,400 shortly after. | A007 (C005). Senders: A001, A003, A006, A011. Receivers: A010, A012 | T008 to T013 |
| P2 | **Rapid multi-hop chain.** Money moves through four hops in about two hours, a little smaller at each hop (9,800 to 9,200). | A003 (C002) -> A007 (C005) -> A010 (C007) -> A012 (C009) -> A015 (C010) | T014 to T017 |
| P3 | **Circular flow with a shared device.** Funds leave C003, pass through C006 and return to C003 within a day. C003 and C006 also log in from the same laptop. | A004 -> A009 -> A005 -> A004. Device D006 | T018 to T020 |
| P4 | **Shared device across high and medium risk customers.** Three customers use one mobile device. Their accounts also sit on the P2 chain. | D005: C005, C007, C009 | (device links) |
| P5 | **Repeated just-below-threshold transfers.** Three transfers of 9,850 to 9,900 between two accounts within 45 minutes, which looks like possible structuring below a 10,000 reporting threshold. | A013 (C009) -> A008 (C005) | T021 to T023 |

Everything else (T001 to T007, T024 to T028) is ordinary background activity, so the patterns don't stand out trivially.

## Good demo questions

- Which accounts belong to Vikram Rao? (A007, A008)
- Show the transaction path between Priya Nair and Divya Menon. (P2, 4 hops)
- Which accounts act as common intermediaries? (A007)
- Which customers share the same device? (D005, D006)
- Why might Rohan Kapoor's network deserve further investigation? (P3)

## See it in Neo4j Browser

```cypher
// Whole graph
MATCH (n) WHERE n:Customer OR n:Account OR n:Device
OPTIONAL MATCH (n)-[r]->(m)
RETURN n, r, m

// P2 chain
MATCH p = (:Account {account_id: 'A003'})-[:SENT_TO*4]->(:Account {account_id: 'A015'})
RETURN p
```
