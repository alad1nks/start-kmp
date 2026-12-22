package com.alad1nks.startkmp.feature.designsystem.component

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.alad1nks.startkmp.feature.designsystem.theme.AppSpacing
import com.alad1nks.startkmp.resources.Res
import com.alad1nks.startkmp.resources.appString
import com.alad1nks.startkmp.resources.ds_empty
import com.alad1nks.startkmp.resources.ds_error
import com.alad1nks.startkmp.resources.ds_loading
import com.alad1nks.startkmp.resources.ds_retry

@Composable
fun LoadingState(
    modifier: Modifier = Modifier,
    label: String = appString(Res.string.ds_loading),
) {
    StatePanel(modifier.semantics(mergeDescendants = true) {}) {
        CircularProgressIndicator()
        Text(label, style = MaterialTheme.typography.bodyMedium, textAlign = TextAlign.Center)
    }
}

@Composable
fun EmptyState(
    modifier: Modifier = Modifier,
    title: String = appString(Res.string.ds_empty),
    message: String? = null,
    action: (@Composable () -> Unit)? = null,
) {
    StatePanel(modifier) {
        StateText(title, message)
        action?.invoke()
    }
}

@Composable
fun ErrorState(
    message: String,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier,
    title: String = appString(Res.string.ds_error),
    retryText: String = appString(Res.string.ds_retry),
) {
    StatePanel(modifier) {
        StateText(title, message, isError = true)
        SecondaryButton(retryText, onRetry)
    }
}

@Composable
private fun StatePanel(modifier: Modifier, content: @Composable () -> Unit) {
    BoxWithConstraints(modifier.fillMaxWidth(), contentAlignment = Alignment.Center) {
        // A scrolling parent already lets the panel grow to fit all content.
        val scroll = if (constraints.hasBoundedHeight) Modifier.verticalScroll(rememberScrollState()) else Modifier
        Column(
            modifier =
                Modifier
                    .widthIn(max = 480.dp)
                    .then(scroll)
                    .padding(AppSpacing.large)
                    .semantics { liveRegion = LiveRegionMode.Polite },
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(AppSpacing.medium),
        ) {
            content()
        }
    }
}

@Composable
private fun StateText(title: String, message: String?, isError: Boolean = false) {
    Text(
        text = title,
        modifier = Modifier.semantics { heading() },
        style = MaterialTheme.typography.titleLarge,
        color = if (isError) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurface,
        textAlign = TextAlign.Center,
    )
    if (message != null) {
        Text(
            text = message,
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            textAlign = TextAlign.Center,
        )
    }
}
