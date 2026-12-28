# Section 0: Start here

## 0.1 Hook and what we build
This report says London earned one thousand and thirty-one pounds less than it really did. The pipeline was green. No errors. The number was still wrong.

Finding mistakes like this is the job of a data engineer.

In this course we build a full data platform on AWS. It starts with messy files in S3 and ends with a table that matches the billing system to the penny.

Each topic has two parts. First a lesson: what the service is, why it exists, and when to use it. Then a lab: a ticket, like at work, where something is broken and you fix it.

You don't need an AWS account or a card to follow the labs. They run on your laptop, and I'll show you where to click on real AWS.

Our company is ParcelFlow. It delivers parcels in six UK cities.

Orders come from a database. Invoices come from an API. Scanners send an event every time a parcel moves.

First, everything lands in S3, exactly as it arrived. We call that bronze.

Then Spark cleans it. That's silver.

Then we build tables the business can trust. That's gold.

Around it, we add what real companies need: security, checks, alerts and automation.

## 0.2 What a data engineer does
Think about water in a city. Rain falls in the hills. Nobody drinks it there. Somebody collects it, cleans it, tests it and pipes it to your kitchen. You only notice them when the tap goes brown.

Data works the same way. Orders, payments and clicks are the rain. A data engineer collects them, cleans them, tests them and delivers them to people who make decisions.

A data analyst asks, "What happened to sales last month?" A data scientist asks, "What will happen next month?" A data engineer makes sure both of them get the right data, on time, every day.

What does a normal day look like? In the morning you check that last night's loads finished and that the numbers look right. Then someone says a report is wrong, and you find out why. In the afternoon you build something new: a source, a table, a check. And you spend more time than you expect talking to people, because most data problems start with a misunderstanding.

Two words you'll hear a lot. ETL means extract, transform, load: you clean the data before you store it in the warehouse. ELT means you load it raw first, and transform it afterwards. In a lakehouse we usually keep the raw copy first. If our cleaning code has a mistake, we can fix the code and run it again, because the original is still there.

Remember this rule for the whole course: **never lose the raw data.**

## 0.3 Set up your laptop
You need two things: Python 3.11 or newer, and Java 17 or newer. Java is only for the Spark labs.

On Windows, I recommend WSL. It gives you Linux inside Windows, and Spark works there without extra tools. Open PowerShell as administrator, type `wsl --install`, and restart.

On a Mac, use Homebrew: `brew install python openjdk@17`.

On Ubuntu or WSL: `sudo apt install python3-venv openjdk-17-jdk`.

Now get the code from the link in the description. Open a terminal in the course folder and make a virtual environment.

A virtual environment is a private box for this project's packages, so they don't clash with anything else on your laptop.

Install the requirements. This takes a few minutes, because Spark is big.

Then run the check: `python code/setup_check.py`. When the last line says Ready, so are you. If a line says FIX, it tells you what to do.

One honest note. The labs use an emulator called moto, a small copy of AWS on your laptop. The code you write is the same code you would write for AWS. But an emulator can't show real speed, real limits or a real bill, and it checks fewer permissions. I'll tell you each time that matters.

**Pause and try:** run the check, then run `python code/parcelflow.py`. How many parcels did the company export? You should see 11,242. By the end of the course you'll know why only 11,190 of them are good.
