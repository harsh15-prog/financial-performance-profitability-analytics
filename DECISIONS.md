# Finance project design decisions

- Use the invoice and bill IDs as the document links across tabs. Separate line-level recognition and dated settlements so a partial payment changes aging without changing profit.
- Add one supporting Settlements tab to the ten requested tabs. A single tab can hold both types of cash events because each row has exactly one parent document.
- Use typed amounts, stable IDs and generated line values in PostgreSQL. Keep grouped document checks within the planned ETL publication so correlated edits are validated together. [PostgreSQL constraints](https://www.postgresql.org/docs/15/ddl-constraints.html)
- Use a fictional INR business with tax-exclusive demo data. Start with 50,000 invoice lines and 25,000 operating-expense lines as the proposed historical mix.
