package com.alad1nks.startkmp.feature.designsystem.component

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.alad1nks.startkmp.feature.designsystem.theme.AppSpacing
import com.alad1nks.startkmp.resources.Res
import com.alad1nks.startkmp.resources.appString
import com.alad1nks.startkmp.resources.ds_back

/** The host owns window insets. Actions move below the title when horizontal space is limited. */
@Composable
fun AppTopBar(
    title: String,
    modifier: Modifier = Modifier,
    onBack: (() -> Unit)? = null,
    actions: (@Composable () -> Unit)? = null,
) {
    Surface(modifier.fillMaxWidth(), color = MaterialTheme.colorScheme.surfaceContainerLow) {
        BoxWithConstraints(Modifier.padding(horizontal = AppSpacing.medium, vertical = AppSpacing.small)) {
            val compact = maxWidth < 560.dp * LocalDensity.current.fontScale.coerceAtLeast(1f)
            val actionWidth = maxWidth / 2
            Column(verticalArrangement = Arrangement.spacedBy(AppSpacing.small)) {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(AppSpacing.small),
                ) {
                    if (onBack != null) {
                        TextButton(onClick = onBack) { Text(appString(Res.string.ds_back)) }
                    }
                    Text(
                        text = title,
                        style = MaterialTheme.typography.titleLarge,
                        modifier = Modifier.weight(1f).padding(vertical = AppSpacing.small).semantics { heading() },
                    )
                    if (!compact && actions != null) {
                        FlowRow(
                            modifier = Modifier.widthIn(max = actionWidth),
                            horizontalArrangement = Arrangement.spacedBy(AppSpacing.small),
                        ) { actions() }
                    }
                }
                if (compact) actions?.invoke()
            }
        }
    }
}
