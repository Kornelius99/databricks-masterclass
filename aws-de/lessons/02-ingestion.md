# Section 2: Bringing data in

## 2.1 Full loads, incremental loads and CDC
There are three ways to copy a table.

A **full load** copies everything, every time. It's simple, and it's always complete. For a small table, such as six depots, do this and move on. For fifty million parcels, it's slow and it puts pressure on the source.

An **incremental load** copies only what changed. You need a column that tells you, such as `updated_at`. You remember the highest value you've seen. That's the **watermark**. Next time, you ask for rows after it.

It has two blind spots. If a row is deleted in the source, you never see it, because it isn't there to be read. And if a row is saved late with an older time, your watermark has already passed it.

**CDC** means change data capture. Databases write every change to a log before they change the table. CDC reads that log, so it sees inserts, updates and deletes, in order. AWS DMS does this for you: first a full copy, then the changes, written to S3 or to another database.

CDC is powerful, but you have more to look after. The source database must keep its log long enough. If your DMS task stops for a weekend, that log grows, and it can fill the source's disk.

How do I choose? Small table: full load. Big table, no deletes, a reliable `updated_at`: incremental. Deletes matter, or you need changes within minutes: CDC.

Now the word you'll hear in every interview: **idempotent**. It means running something twice gives the same result as running it once. Pressing a lift button twice is idempotent. Pressing "pay" twice should be. Jobs fail and get retried, so every load must be safe to repeat.

### Lab 3: load only what changed
**Ticket:** "The full load takes three hours. Load only changes, and don't break when the network drops."

We keep the watermark in DynamoDB. The first run takes 5,565 rows. The second run finds nothing, which is correct.

Now a week of new parcels arrives, plus one old parcel that changed. And the job crashes, right after it writes the file.

Pause. What should the watermark be now: the old value or the new one?

The old one. We move the watermark **last**, only after the data is safe. If we moved it first and then crashed, those rows would be lost, and nobody would know.

On the retry we read the same window again. The file name comes from the window, so the retry replaces the same file. No duplicate.

Look at one more detail: the update has a condition. It only works if the watermark is still what we read. If two copies of the job run at the same time, only one can move it.

On real AWS: a Glue job reads RDS through a connection, and the control table is the same DynamoDB table.

**Interview question:** What does a watermark miss, and how would you catch it?

## 2.2 Events: Lambda, SQS, SNS and EventBridge
You can check the door every five minutes to see if a parcel arrived. Or you can fit a doorbell. Events are doorbells.

**Lambda** runs your code when something happens. No servers. You pay while it runs. A normal run can last up to thirty minutes. Older tutorials and exam questions may still say fifteen. So it's good for small files and simple steps, and wrong for a two-hour join. That's a Glue job.

Now the messengers. **SQS** is a queue: messages wait until a worker takes them. **SNS** is a megaphone: one message goes to many listeners at once. **EventBridge** is a smart post office: it reads each event and sends it to the right place using rules. It also runs schedules.

Why put SQS between S3 and Lambda? Three reasons. If ten thousand files land at once, the queue holds them while Lambda works through them. If Lambda fails, the message comes back and is tried again. And if a message keeps failing, SQS moves it to a **dead-letter queue**, so one bad file can't block the good ones.

The most important rule: standard queues deliver **at least once**. That means sometimes twice. Your code must expect it. We write down each file we've loaded, and skip it if we see it again.

The second rule: when Lambda reads ten messages and one fails, tell AWS which one. That setting is called **partial batch response**. Without it, all ten come back, and you do nine jobs again.

And set the queue's visibility timeout longer than your function's timeout. AWS recommends at least six times. Otherwise a second worker takes the message while the first is still busy.

### Lab 4: one bad file must not stop the rest
**Ticket:** "Load each file when it lands. One bad file must not block the others."

Three good files and one broken file arrive. The broken one isn't a CSV at all. It's an HTML error page: "502 Bad Gateway". This happens a lot in real life.

The good files load. The bad one fails three times and goes to the dead-letter queue.

Then the same file event comes a second time. We skip it.

Now the source sends a fixed file, and we replay the old message.

I made a real mistake here when I built this lab, and the check caught it. My first version remembered each file by the ID inside the message. But the replayed message still had the ID of the old, broken file. So the fixed file was loaded twice.

The fix: use the ID of the file you actually read, not the one the message describes.

**An event tells you that something happened. It doesn't tell you what's there now.**

On real AWS: S3, Properties, Event notifications, send to SQS. Then add the queue as a Lambda trigger, and turn on "Report batch item failures".

**Interview question:** Your Lambda ran twice for one file. Is that a bug in AWS?

## 2.3 APIs, files from partners and SaaS
Not all data comes from a database. Three more sources you'll meet in your first year.

**APIs.** Five things to handle every time.

Pages: the API gives you 500 rows and a link to the next page. Keep going until there's no next link.

Limits: too many calls and you get error 429. Wait, then try again, a little longer each time. Add a random part to the wait, so a hundred workers don't all come back in the same second.

Errors: retry 429 and 5xx errors. Don't retry a 401. Your password won't become right on the third try.

Secrets: keep the key in Secrets Manager, never in code.

Money: our billing API sends pence as whole numbers. £12.50 arrives as 1250. Keep it whole until the last step, because decimals in floating point are not exact.

And save the raw answer to S3 before you change anything. If your code has a mistake, you can fix it without calling the API ten thousand times again.

**Files from partners.** They usually arrive by SFTP. AWS Transfer Family gives partners an SFTP address that writes straight to S3. Agree three things in writing: the file name, the time it arrives, and how you'll know it's complete. A common trick is a small "done" file, sent last.

**SaaS apps.** For Salesforce and similar tools, Amazon AppFlow copies data to S3 on a schedule, without code. Check first that it supports the exact object and volume you need.

Whatever the source, agree a **data contract**: the columns, their types, what a row means, and who to call when it breaks. It can be one page. Most night-time incidents start because somebody changed a column and didn't know that anyone was using it.

**Pause and try:** look at `invoices()` in `code/parcelflow.py`. A refund is a second row with the same invoice number. What happens to your revenue if you simply add up all the amounts? We meet this mistake again in lab 15.
