package com.alad1nks.startkmp.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assert
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.getUnclippedBoundsInRoot
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import androidx.compose.ui.test.v2.runDesktopComposeUiTest
import androidx.compose.ui.unit.Density
import com.alad1nks.startkmp.feature.designsystem.component.AppDialog
import com.alad1nks.startkmp.feature.designsystem.component.AppTextField
import com.alad1nks.startkmp.feature.designsystem.component.AppTopBar
import com.alad1nks.startkmp.feature.designsystem.component.EmptyState
import com.alad1nks.startkmp.feature.designsystem.component.ErrorState
import com.alad1nks.startkmp.feature.designsystem.component.LoadingState
import com.alad1nks.startkmp.feature.designsystem.component.PrimaryButton
import com.alad1nks.startkmp.feature.designsystem.component.SecondaryButton
import com.alad1nks.startkmp.feature.designsystem.theme.AppSpacing
import com.alad1nks.startkmp.feature.designsystem.theme.AppTheme
import com.alad1nks.startkmp.resources.LocalAppLanguage
import com.alad1nks.startkmp.resources.Res
import com.alad1nks.startkmp.resources.about
import com.alad1nks.startkmp.resources.appString
import com.alad1nks.startkmp.resources.ds_cancel
import com.alad1nks.startkmp.resources.settings
import com.dropbox.differ.SimpleImageComparator
import com.github.takahirom.roborazzi.RoborazziOptions
import io.github.takahirom.roborazzi.captureRoboImage
import org.junit.Assume.assumeTrue
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

@OptIn(ExperimentalTestApi::class)
class DesignSystemScreenshotTest {
    // These interaction checks run locally without capturing images.
    @Test
    fun editAndConfirm() =
        runDesktopComposeUiTest(width = 360, height = 640) {
            var name by mutableStateOf("")
            var showDialog by mutableStateOf(false)
            var saved: String? = null
            setContent {
                AppTheme(darkTheme = false) {
                    Column {
                        AppTextField(
                            value = name,
                            onValueChange = { name = it },
                            label = "Name",
                            errorMessage = if (name.isBlank()) "Required" else null,
                        )
                        PrimaryButton("Save", { showDialog = true }, enabled = name.isNotBlank())
                    }
                    if (showDialog) {
                        AppDialog(
                            title = "Save changes?",
                            message = name,
                            onConfirm = {
                                saved = name
                                showDialog = false
                            },
                            onDismiss = { showDialog = false },
                            confirmText = "Yes",
                            dismissText = "No",
                        )
                    }
                }
            }
            onNodeWithText("Save").assertIsNotEnabled()
            onNode(hasSetTextAction()).assert(SemanticsMatcher.expectValue(SemanticsProperties.Error, "Required"))
            onNode(hasSetTextAction()).performTextInput("Алия")
            onNodeWithText("Required").assertDoesNotExist()
            onNodeWithText("Save").assertIsEnabled().performClick()
            onNodeWithText("No").performClick()
            onNodeWithText("Save changes?").assertDoesNotExist()
            assertEquals(null, saved)
            onNodeWithText("Save").performClick()
            onNodeWithText("Yes").performClick()
            onNodeWithText("Save changes?").assertDoesNotExist()
            assertEquals("Алия", saved)
        }

    @Test
    fun retryAndEmptyAction() =
        runDesktopComposeUiTest(width = 320, height = 640) {
            var failed by mutableStateOf(true)
            var loading by mutableStateOf(false)
            setContent {
                AppTheme(darkTheme = true) {
                    CompositionLocalProvider(LocalDensity provides Density(1f, 2f)) {
                        when {
                            failed -> ErrorState("Offline", { failed = false }, retryText = "Retry")
                            loading -> LoadingState(label = "Loading")
                            else -> EmptyState { SecondaryButton("Refresh", { loading = true }) }
                        }
                    }
                }
            }
            onNodeWithText("Retry").assertIsDisplayed().performClick()
            onNodeWithText("Offline").assertDoesNotExist()
            onNodeWithText("Refresh").assertIsDisplayed().performClick()
            onNodeWithText("Loading").assertIsDisplayed()
        }

    @Test
    fun topBarReflowsWithFontScale() =
        runDesktopComposeUiTest(width = 720, height = 640) {
            var scale by mutableStateOf(1f)
            setContent {
                AppTheme(darkTheme = false) {
                    CompositionLocalProvider(LocalDensity provides Density(1f, scale)) {
                        AppTopBar(title = "Profile") {
                            SecondaryButton("Enlarge", onClick = { scale = 2f })
                        }
                    }
                }
            }
            val title = onNodeWithText("Profile")
            val action = onNodeWithText("Enlarge")
            title.assert(SemanticsMatcher.keyIsDefined(SemanticsProperties.Heading))
            assertTrue(action.getUnclippedBoundsInRoot().left >= title.getUnclippedBoundsInRoot().right)
            action.performClick()
            action.assertIsDisplayed()
            assertTrue(action.getUnclippedBoundsInRoot().top >= title.getUnclippedBoundsInRoot().bottom)
        }

    @Test
    fun compactForm() =
        checkScreen("form", language = "en") {
            Column(verticalArrangement = Arrangement.spacedBy(AppSpacing.medium)) {
                AppTopBar(title = "Profile", onBack = {})
                Column(
                    Modifier.padding(horizontal = AppSpacing.medium),
                    verticalArrangement = Arrangement.spacedBy(AppSpacing.medium),
                ) {
                    AppTextField("", {}, "Name", Modifier.fillMaxWidth(), errorMessage = "Enter a name")
                    PrimaryButton("Save", {}, Modifier.fillMaxWidth(), enabled = false)
                    SecondaryButton("Cancel", {}, Modifier.fillMaxWidth())
                }
            }
        }

    @Test
    fun darkRussianLargeType() =
        checkScreen("error-ru", language = "ru", dark = true, fontScale = 1.5f) {
            Column {
                AppTopBar(title = appString(Res.string.settings), onBack = {})
                ErrorState("Проверьте подключение к сети.", onRetry = {})
            }
        }

    @Test
    fun wideKazakh() =
        checkScreen("empty-kk", language = "kk", width = 960) {
            Column {
                AppTopBar(title = appString(Res.string.settings), onBack = {}) {
                    SecondaryButton(appString(Res.string.about), {})
                }
                EmptyState(Modifier.fillMaxSize()) {
                    PrimaryButton(appString(Res.string.ds_cancel), {})
                }
            }
        }

    private fun checkScreen(
        name: String,
        language: String,
        width: Int = 360,
        dark: Boolean = false,
        fontScale: Float = 1f,
        content: @Composable () -> Unit,
    ) {
        assumeTrue("Screenshots run only in GitHub Actions", System.getenv("GITHUB_ACTIONS") == "true")
        runDesktopComposeUiTest(width = width, height = 640) {
            setContent {
                CompositionLocalProvider(
                    LocalAppLanguage provides language,
                    LocalDensity provides Density(1f, fontScale),
                ) {
                    AppTheme(darkTheme = dark) {
                        Surface(modifier = Modifier.fillMaxSize().testTag("kit"), content = content)
                    }
                }
            }
            onNodeWithTag("kit").assertIsDisplayed()
            mainClock.advanceTimeBy(1_000)
            waitForIdle()
            captureToImage().captureRoboImage(
                filePath = "src/jvmTest/screenshots/design-system-$name.png",
                roborazziOptions =
                    RoborazziOptions(
                        compareOptions =
                            RoborazziOptions.CompareOptions(
                                changeThreshold = 0F,
                                imageComparator = SimpleImageComparator(maxDistance = 0F),
                            ),
                    ),
            )
        }
    }
}
