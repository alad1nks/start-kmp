#!/bin/sh
# Prepare a fresh machine or cloud agent environment for the checks in AGENTS.md by running them once.
# Usage: sh .agents/prepare-checks.sh [--maven-central-mirror] [desktop] [android] [web]
#
# This header is the single list of hosts a build needs over HTTPS. Allow them before the first run.
#   services.gradle.org                   Gradle distribution for the wrapper; redirects to
#   github.com                            the release download, which redirects to
#   release-assets.githubusercontent.com  the archive
#   api.foojay.io                         lookup of the daemon JDK; redirects to
#   corretto.aws                          the Amazon Corretto 21 archive, about 200 MB
#   dl.google.com                         Google Maven (AndroidX libraries and, in projects with Android, the plugin
#                                         that the root build loads for every task) and the Android SDK packages
#   repo.maven.apache.org                 Maven Central
#   plugins.gradle.org                    Gradle Plugin Portal (toolchain resolver settings plugin); redirects to
#   plugins-artifacts.gradle.org          the plugin files
# Web only:
#   nodejs.org                            Node.js distribution
#   github.com                            Yarn release, again through release-assets.githubusercontent.com,
#                                         and an npm dependency that Yarn reads from a GitHub repository
#   codeload.github.com                   the archive of that dependency
#   registry.yarnpkg.com                  npm packages
# Only with --maven-central-mirror:
#   maven-central.storage-download.googleapis.com  Google-hosted mirror that replaces repo.maven.apache.org
#
# Daemon JDK: gradle/gradle-daemon-jvm.properties requires vendor Amazon, version 21. JAVA_HOME or a JDK 21 of
# another vendor is not accepted; with the hosts above Gradle downloads the JDK itself into its user home.
# iOS checks need a Mac and the browser tests in :core:storage:js need Chrome. Neither runs here.
#
# A setup script that fails can stop a cloud session from starting, and a slow one may run again in every session.
# There, call this script by the path of the checkout, name only what the session needs and ignore the status,
# e.g. `sh <checkout>/.agents/prepare-checks.sh desktop || true`.
set -u
usage() {
  echo "Usage: sh .agents/prepare-checks.sh [--maven-central-mirror] [desktop] [android] [web]"
  echo "Runs the Gradle tasks help and detekt, then the local checks of each platform that exists (default: all"
  echo "of them). Android needs an SDK: ANDROID_HOME, ANDROID_SDK_ROOT or local.properties."
  echo "--maven-central-mirror  write a user-level Gradle init script that resolves Maven Central from"
  echo "                        its Google-hosted mirror, for HTTP 429. Disposable environments only."
}
mirror=false chosen=''
for arg in "$@"; do
  case "$arg" in
    --maven-central-mirror) mirror=true ;;
    desktop | android | web) chosen="$chosen $arg" ;;
    -h | --help) usage; exit 0 ;;
    *) usage >&2; exit 2 ;;
  esac
done
cd "$(dirname "$0")/.." || exit 1
# GitHub sets GITHUB_ACTIONS=true on its runners, including those that host coding agents, and the JVM tests
# run the screenshot cases when they see it. Preparation must never do that, so no run below inherits it.
unset GITHUB_ACTIONS
if "$mirror"; then
  init="${GRADLE_USER_HOME:-$HOME/.gradle}/init.d/maven-central-mirror.init.gradle"
  mkdir -p "$(dirname "$init")" && cat > "$init" << 'EOF' || exit 1
// Written by .agents/prepare-checks.sh --maven-central-mirror. Delete this file to use Maven Central again.
def mirror = { repositories ->
    repositories.withType(MavenArtifactRepository).configureEach { repo ->
        if (repo.url != null && repo.url.toString().startsWith('https://repo.maven.apache.org/maven2')) {
            repo.url = URI.create('https://maven-central.storage-download.googleapis.com/maven2/')
        }
    }
}
beforeSettings { mirror(it.pluginManagement.repositories); mirror(it.dependencyResolutionManagement.repositories) }
allprojects { mirror(buildscript.repositories); mirror(repositories) }
EOF
  echo "Wrote $init"
fi
passed='' failed='' skipped=''
for platform in $chosen; do [ -d "${platform}App" ] || skipped="$skipped $platform (not in this project)"; done
gradle() { echo "+ ./gradlew $*"; ./gradlew "$@"; }
run() { # run <group> <tasks>: record the result and carry on, so one failing group does not stop the others
  group=$1; shift
  if gradle "$@"; then passed="$passed $group"; else failed="$failed $group"; fi
}
selected() { # selected <platform>: the app module exists and the arguments, if any, name the platform
  [ -d "${1}App" ] && case " ${chosen:- desktop android web} " in *" $1 "*) true ;; *) false ;; esac
}
# Wrapper, daemon JDK and plugins. A rate limit is transient and Gradle keeps what it has downloaded.
attempt=1
until gradle help; do
  if [ "$attempt" -ge 3 ]; then
    echo "prepare-checks: Gradle cannot start. Report the error above and check the hosts in this script's header."
    exit 1
  fi
  attempt=$((attempt + 1)); echo "Attempt $attempt of 3 in 30 s"; sleep 30
done
run detekt detekt
if selected desktop; then run desktop jvmTest :desktopApp:jar; fi
if ! selected android; then :
elif [ -n "${ANDROID_HOME:-}${ANDROID_SDK_ROOT:-}" ] || [ -f local.properties ]; then
  run android testAndroidHostTest :androidApp:assembleDebug
else skipped="$skipped android (no Android SDK configured)"; fi
if selected web; then run web :webApp:jsBrowserDistribution; fi
echo "prepare-checks: passed:${passed:- none}; failed:${failed:- none}; skipped:${skipped:- none}"
[ -z "$failed" ]
