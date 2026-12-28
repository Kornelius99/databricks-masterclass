# Section 7: Job ready

## 7.1 How to handle an incident
Your phone rings. The dashboard is wrong, and a meeting starts at nine. What do you do first?

Not fix it. First, **say you're looking at it**, and tell people whether they can use the number. Silence is worse than bad news.

Second, **how big is it?** Which tables, which days, who uses them?

Third, **stop the damage**. Pause the next jobs. Put yesterday's version back. With Iceberg you can go back to the last good snapshot.

Fourth, **find the cause**. Start at the wrong number and walk back: gold, silver, bronze, source. At each step ask, "Is it right here?" The problem is between the last right place and the first wrong place.

Fifth, **fix it and prove it**. Run it again and reconcile.

Last, **write it down**. What happened, why, and which check would have caught it. No blame. If one tired person can break production, the system needs a better guard.

### Lab 15: six incidents
For each one, look at the wrong number first and guess before I fix it.

**One: revenue doubled after a retry.** The job adds rows. Run it twice, and you get everything twice. The fix is to replace the day, not add to it.

**Two: some parcels never arrive.** They were saved late, with an old time. Our watermark had already passed. "Greater than the watermark" finds none of them. So we read again from one day earlier, and remove duplicates by parcel ID. All five appear.

**Three: revenue is too high after a join.** The true number is £70,277.62. After the join we have £71,620.68. A refund is a second invoice row, so those parcels appear twice. Make one invoice row per parcel first, then join. Always compare the row count before and after a join.

**Four: the status column says "next day".** The source put a new column in the middle, and our reader used positions. Read by column name.

**Five: one Spark task runs for an hour.** One key has most of the rows. We add a salt, and the biggest part falls to 1,531 rows.

**Six: we differ from finance by one hour of parcels.** We used UTC days. Finance uses UK days. In summer the UK is one hour ahead of UTC, so a parcel booked at half past midnight belongs to a different day. Store in UTC, and report in the business's time zone.

**Interview question:** Tell me about a time a pipeline broke. Use this order: what users saw, what I checked, what I found, how I fixed it, and what I added so it can't happen again.

## 7.2 Lab 16: the capstone
Now we put it together. Raw files go to S3. Spark makes silver. We build a gold table in Iceberg and put it in the Glue catalog.

Run it. The source has 11,242 rows, and every one is explained: silver, quarantine or duplicate.

Gold has 84 rows: fourteen days times six depots. It covers 10,521 delivered parcels. We booked £70,277.62. After refunds, £68,934.56.

Then we compare with the billing system. The same, to the penny.

Run it again. Nothing changes.

Think back to the first lesson. Messy files, and a number nobody could trust. Now you can say where every row went and why the total is right. That's the job.

**Your turn.** Make it yours. Add the customer dimension from lab 9. Add the checks from lab 13. Start it with the state machine from lab 11. Then change the company: a cinema, a gym, a food bank. Don't put ParcelFlow in your portfolio exactly as it is, because other people will have it too.

## 7.3 System design interview
 "Design a platform for a parcel company. Two million parcels a day. The depots want live status. Finance wants a daily report."
Don't draw yet. Ask questions for five minutes.

How live is "live": five seconds or five minutes? How long do we keep data? Is there personal data? What happens if the report is late? Who will look after it?

Then do some simple maths, out loud. Two million parcels, ten scans each: twenty million events a day. Divide by 86,400 seconds, and it's about 230 a second. Say five times that at the peak: around 1,200. One shard takes 1,000 records a second, so we need at least two. With room to grow, four.

Twenty million events at half a kilobyte is ten gigabytes a day. That isn't big data. So don't design for Netflix.

Two paths. The live path: scanners, Kinesis, Lambda, DynamoDB. The depot screen reads the latest status of each parcel from DynamoDB.

The daily path: Firehose writes the same events to S3. Orders come from the database with DMS. Glue builds silver and gold in Iceberg. Step Functions runs it and checks the totals. Finance reads it with Athena, or Redshift if many people use it.

Now talk about what can break. Scans arrive twice: use the event ID. They arrive out of order: update DynamoDB only if the event is newer. Depot offline: scans come late, so rebuild the last three days each night. A bug in the code: bronze is still there, so run it again.

Finish with the choice you're least sure about: "I chose Kinesis and not Kafka because the team is small. If you already run Kafka, I'd use MSK."

Saying what you gave up is what makes you sound senior.

## 7.4 The exam, your CV and what's next
The AWS Certified Data Engineer Associate exam, DEA-C01, has four parts. Ingestion and transformation is 34 percent. Data store management is 26. Operations and support is 22. Security and governance is 18.

This course gives you a base for each part, but it isn't a full exam course. Read the official guide, and do practice questions. AWS updates the guide: version 1.2 came out in November 2026.

A certificate can help you get an interview. A project you can explain helps you pass it.

**Your CV.** Write what you did and what changed. Only write what is true. If it's a course project, say so.

Weak: "Worked with AWS Glue and S3."

Better: "Built a course project on S3, Spark and Iceberg that reconciles 11,242 source rows and matches billing totals exactly. Safe to re-run."

When someone asks, "Did you run this on real AWS?", tell the truth. "I built it on an emulator, then ran these parts on my own account." So do run some parts: S3, Glue and Athena are a good start.

**What next?** Do lab 3 again without looking at my code. Then learn Terraform or Airflow, whichever appears more in the job adverts near you. Then go deeper into Spark.

If you got this far, you've done more than most people who start. Tell me in the comments: which lab was the hardest? I read them, and the next video comes from your answers.
