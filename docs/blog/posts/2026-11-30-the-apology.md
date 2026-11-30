---
title: The Apology
date: 2026-11-30
authors:
  - mark
categories:
  - DevSecOps
  - Release Engineering
  - Retrospective
description: >-
  In 2021 I shipped a plugin release that took other people's websites down. This is what I said, and what I should have said.
slug: the-apology
provenance: machine
---

On 1 March 2021, from 08:37 in the morning, a release I was responsible for crashed other people's websites. For about four hours.

<!-- more -->

It was a WordPress plugin. We pulled the version, shipped the previous one again under a new number, and I wrote this:

> I'm sorry we shipped a broken version of the plugin earlier today and we reverted to a stable version with the latest update.

And, further down:

> We're working tirelessly to bring you an amazing experience and are introducing a test automation and coding standards.

## What was good about it

It was the same day. It said what happened, when, and for how long. It said *we*, then it was signed by one person.

The day after came instructions: download the last good version, delete the folder, put the old one back. And the only sentence anyone needed first: your content is untouched, it doesn't live in the plugin.

## What was missing

!!! warning ""

    Read the promise again. There's a sentence in it that sounds like a control, and it isn't one. *Are introducing.* No date. No check anyone could look at. No release that would have been stopped by it.

We did get to work. Linting and an automated release process landed over the following weeks. I can still point to them. A test that would have caught that release, I can't find.

That isn't a confession. It's the point. An apology is read once. A promise is read once. A gate is read by every release after it, including the ones you ship in a hurry.*

\* Those are the ones.

## Monday

Find your last public apology. Find the sentence that says what will be different.

Now show me what would stop it today.

*The 2021 notices appeared on my personal site.*
