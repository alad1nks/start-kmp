#!/usr/bin/env python3
"""Validate release inputs and configure app-only signing in an ephemeral CI checkout."""
import datetime
import hashlib
import json
import os
import pathlib
import plistlib
import re
import subprocess
import sys
import uuid


def fail(message):
    raise SystemExit(f"::error::{message}")


def signing_identity(profile, identities):
    valid = set(re.findall(r"\b[0-9A-Fa-f]{40}\b", identities.upper()))
    for certificate in profile.get("DeveloperCertificates", []):
        fingerprint = hashlib.sha1(certificate).hexdigest().upper()
        if fingerprint in valid:
            return fingerprint
    fail("No valid signing identity matches the provisioning profile. Check the distribution "
         "certificate/private key and regenerate the profile for that certificate if necessary.")


def configure_project(project, team_id, profile_name, build_number, identity="Apple Distribution"):
    """Override only the app's Release target, never project or package settings."""
    objects = project["objects"]
    targets = [objects[key] for key in objects[project["rootObject"]]["targets"]
               if objects[key].get("name") == "iosApp"
               and objects[key].get("productType") == "com.apple.product-type.application"]
    if len(targets) != 1:
        fail("Expected exactly one iosApp application target")
    configs = objects[targets[0]["buildConfigurationList"]]["buildConfigurations"]
    releases = [objects[key] for key in configs if objects[key]["name"] == "Release"]
    if len(releases) != 1:
        fail("Expected exactly one iosApp Release configuration")
    settings = releases[0]["buildSettings"]
    settings.update({
        "DEVELOPMENT_TEAM": team_id,
        "CODE_SIGN_STYLE": "Manual",
        "CODE_SIGN_IDENTITY": identity,
        "PROVISIONING_PROFILE_SPECIFIER": profile_name,
        "CURRENT_PROJECT_VERSION": build_number,
    })
    # Remove any legacy UUID override so it cannot conflict with the selected profile name.
    settings.pop("PROVISIONING_PROFILE", None)
    for key, additions in {
        "FRAMEWORK_SEARCH_PATHS": [
            "$(SRCROOT)/../shared/build/xcode-frameworks/$(CONFIGURATION)/$(SDK_NAME)",
        ],
        "OTHER_LDFLAGS": ["-framework", "Shared"],
    }.items():
        existing = settings.get(key, ["$(inherited)"])
        if isinstance(existing, str):
            existing = [existing]
        settings[key] = existing + additions


def release_bundle_id():
    # Resolve xcconfig substitutions such as $(TEAM_ID) using the same scheme as archive.
    targets = json.loads(subprocess.check_output([
        "xcodebuild", "-project", "iosApp/iosApp.xcodeproj", "-scheme", "iosApp",
        "-configuration", "Release", "-destination", "generic/platform=iOS",
        "-showBuildSettings", "-json",
    ]))
    bundles = [target["buildSettings"].get("PRODUCT_BUNDLE_IDENTIFIER")
               for target in targets if target["target"] == "iosApp"]
    if len(bundles) != 1 or not bundles[0]:
        fail("Cannot resolve the iosApp Release bundle ID")
    return bundles[0]


def main():
    profile_path, export_path, project_path, build_number, keychain = sys.argv[1:]
    bundle_id = release_bundle_id()
    team_id = os.environ["APPLE_TEAM_ID"]
    with open(profile_path, "rb") as source:
        profile = plistlib.load(source)
    entitlements = profile.get("Entitlements", {})
    if team_id not in profile.get("TeamIdentifier", []):
        fail("Provisioning profile does not belong to APPLE_TEAM_ID")
    prefixes = profile.get("ApplicationIdentifierPrefix", [])
    if entitlements.get("application-identifier") not in [f"{prefix}.{bundle_id}" for prefix in prefixes]:
        fail("Provisioning profile must match the explicit app bundle ID")
    if (entitlements.get("get-task-allow", False) or "ProvisionedDevices" in profile
            or profile.get("ProvisionsAllDevices", False) or not entitlements.get("beta-reports-active", False)):
        fail("Use an App Store Connect distribution provisioning profile")
    if profile["ExpirationDate"] <= datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None):
        fail("Provisioning profile has expired")
    uuid.UUID(profile["UUID"])
    profile_uuid = profile["UUID"]
    if not isinstance(profile.get("Name"), str) or not profile["Name"].strip():
        fail("Provisioning profile must have a name")
    with open(export_path, "wb") as target:
        plistlib.dump({
            "method": "app-store-connect",
            "destination": "export",
            "signingStyle": "manual",
            "teamID": team_id,
            "signingCertificate": "Apple Distribution",
            "provisioningProfiles": {bundle_id: profile_uuid},
            "manageAppVersionAndBuildNumber": False,
            "uploadSymbols": True,
        }, target)
    project_path = pathlib.Path(project_path)
    project = json.loads(subprocess.check_output([
        "plutil", "-convert", "json", "-o", "-", str(project_path),
    ]))
    identities = subprocess.check_output([
        "security", "find-identity", "-v", "-p", "codesigning", keychain,
    ], text=True)
    identity = signing_identity(profile, identities)
    configure_project(project, team_id, profile["Name"], build_number, identity)
    # Xcode accepts XML property lists; only the ephemeral CI checkout is rewritten.
    project_path.write_bytes(plistlib.dumps(project))
    print(profile_uuid)


if __name__ == "__main__":
    main()
