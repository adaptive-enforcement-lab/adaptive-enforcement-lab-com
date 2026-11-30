---
title: A Promotion Is One Line
date: 2026-12-02
authors:
  - mark
categories:
  - DevSecOps
  - GitOps
  - Engineering Patterns
description: >-
  One file per environment, one line per version. Then "what is running?" is a question that you can read.
slug: a-promotion-is-one-line
provenance: machine
---

"What version is in production?"

If that takes a meeting, you don't have an environment. You have a rumour.

<!-- more -->

## One line

We keep one file per environment. One line per component. To promote a version, a bot changes that line and opens a pull request for the next environment.

We went back and counted 148 of them. Every one changed exactly one line in one file.

That isn't elegance. It's the only size a human reliably reads.

## The log answers

Each commit says the same three things: what, which version, where to. So the history isn't a record of the work. It's the answer to the question at the top.

Nobody has to remember. Remembering was never a control.

## Who says yes

A bot opened all of them. One person's account merged nearly all of them. The median wait was two minutes.

I won't dress that up. Some of those approvals were made by an agent, and the ones that were labelled say so: *agent approval, not human sign-off.* The label is the only way to tell. The account looks the same either way.

So don't read the approval as scrutiny. Read it as a gate that can be opened, by someone, for a reason that's written down. If you want a second pair of eyes, you have to say so out loud and make it count. A one-line change makes review possible. It doesn't make it happen.

## Rollback

A bot once promoted a version that broke authentication for everyone's builds. Nineteen minutes later, one line went back to the old number.*

\* See previous commit.

!!! warning ""

    It's boring, and it has one catch. The line only points at a version. If somebody cleaned that version out of the registry, you are rolling back to a name. We've watched a cleanup delete something four environments still pointed at.

## Monday

Pick one component. Find out what's running in each environment without asking anyone.

Time it. That number is your maturity model.

*The mechanics are in [Structured Component Version Promotion](../../build/structured-component-version-promotion/index.md).*
