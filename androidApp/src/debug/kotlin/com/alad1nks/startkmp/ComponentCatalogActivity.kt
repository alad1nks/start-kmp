package com.alad1nks.startkmp

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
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

class ComponentCatalogActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent { ComponentCatalog() }
    }
}

@Composable
private fun ComponentCatalog(initialDark: Boolean = isSystemInDarkTheme()) {
    var dark by rememberSaveable { mutableStateOf(initialDark) }
    AppTheme(darkTheme = dark) {
        Surface(Modifier.fillMaxSize()) {
            Box(Modifier.safeDrawingPadding(), contentAlignment = Alignment.TopCenter) {
                Column(
                    modifier = Modifier.widthIn(max = 720.dp).fillMaxWidth().verticalScroll(rememberScrollState()),
                    verticalArrangement = Arrangement.spacedBy(AppSpacing.medium),
                ) {
                    AppTopBar(title = stringResource(R.string.catalog_title)) {
                        SecondaryButton(
                            text = stringResource(if (dark) R.string.catalog_light else R.string.catalog_dark),
                            onClick = { dark = !dark },
                        )
                    }
                    FormSample()
                    LoadingState()
                    StateSample()
                }
            }
        }
    }
}

@Composable
private fun FormSample() {
    var name by rememberSaveable { mutableStateOf("") }
    var submitted by rememberSaveable { mutableStateOf(false) }
    val invalid = submitted && name.isBlank()
    Column(
        modifier = Modifier.padding(horizontal = AppSpacing.medium),
        verticalArrangement = Arrangement.spacedBy(AppSpacing.medium),
    ) {
        AppTextField(
            value = name,
            onValueChange = {
                name = it
                submitted = false
            },
            label = stringResource(R.string.catalog_name),
            modifier = Modifier.fillMaxWidth(),
            errorMessage = if (invalid) stringResource(R.string.catalog_required) else null,
        )
        FlowRow(
            horizontalArrangement = Arrangement.spacedBy(AppSpacing.small),
            verticalArrangement = Arrangement.spacedBy(AppSpacing.small),
        ) {
            PrimaryButton(stringResource(R.string.catalog_try), { submitted = true })
            SecondaryButton(
                text = stringResource(R.string.catalog_clear),
                enabled = name.isNotEmpty(),
                onClick = {
                    name = ""
                    submitted = false
                },
            )
        }
    }
    if (submitted && !invalid) {
        AppDialog(
            title = stringResource(R.string.catalog_reset),
            message = stringResource(R.string.catalog_reset_message, name),
            onConfirm = {
                name = ""
                submitted = false
            },
            onDismiss = { submitted = false },
        )
    }
}

@Composable
private fun StateSample() {
    var failed by rememberSaveable { mutableStateOf(true) }
    Surface(
        modifier = Modifier.padding(horizontal = AppSpacing.medium, vertical = AppSpacing.small),
        color = MaterialTheme.colorScheme.surfaceContainer,
        shape = MaterialTheme.shapes.large,
    ) {
        if (failed) {
            ErrorState(stringResource(R.string.catalog_offline), onRetry = { failed = false })
        } else {
            EmptyState {
                SecondaryButton(stringResource(R.string.catalog_show_error), onClick = { failed = true })
            }
        }
    }
}

@Preview(widthDp = 360, heightDp = 800, locale = "en")
@Preview(widthDp = 360, heightDp = 920, locale = "kk", fontScale = 1.5f)
@Composable
private fun LightCatalogPreview() {
    ComponentCatalog(initialDark = false)
}

@Preview(widthDp = 840, heightDp = 800, locale = "ru")
@Composable
private fun DarkCatalogPreview() {
    ComponentCatalog(initialDark = true)
}
