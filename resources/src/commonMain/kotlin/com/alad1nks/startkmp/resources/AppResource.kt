package com.alad1nks.startkmp.resources

import androidx.compose.runtime.Composable
import androidx.compose.runtime.compositionLocalOf
import androidx.compose.ui.platform.LocalLocale
import org.jetbrains.compose.resources.StringResource
import org.jetbrains.compose.resources.stringResource

val LocalAppLanguage = compositionLocalOf<String?> { null }

@Composable
fun appString(resource: StringResource): String {
    val code = LocalAppLanguage.current ?: LocalLocale.current.language
    return stringResource(resource.localized(code))
}

internal fun StringResource.localized(code: String): StringResource =
    Res.allStringResources["${code}_$key"] ?: Res.allStringResources["en_$key"] ?: this
