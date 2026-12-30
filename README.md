# ClassiCube MCPE Controls

This repository contains a version-locked source patch and GitHub Actions
workflow for building an Android ClassiCube APK with revised touchscreen
controls. It does not distribute or replace the original ClassiCube APK.

## What the patch changes

- Adds a four-button movement D-pad as the default touch movement layout.
- Keeps the original circular thumbstick available from the Touch Controls
  settings screen.
- Makes tap and hold block actions trace a separate ray through the finger's
  actual screen position, instead of using only the camera-centre target.
- Keeps the normal camera target and desktop mouse behaviour unchanged.
- Gives the modified Android build a separate application ID so it can be
  installed alongside the official ClassiCube app.

## Build

Push to `main` or run **Actions → Build ClassiCube MCPE Controls APK →
Run workflow**. The workflow checks out a pinned ClassiCube revision, applies
the patch, builds and verifies the signed APK, then uploads it as the
`ClassiCube-MCPE-Controls-APK` artifact.

To get the APK, open the successful workflow run in the repository's Actions
tab and download its artifact.

## Important testing note

A successful CI build confirms that the native code compiles and that the APK
is signed and contains the expected package ID. It does not prove touch
behaviour on every Android device. The tap/hold targeting, multitouch controls,
orientation changes, and server-side block updates still need an on-device
play test before calling the build fully verified.

## Source

The patch targets ClassiCube commit
`74622c72624ab4b4418c0dfdb7c9a18b23cfb276` and stops if another source
revision is supplied.
