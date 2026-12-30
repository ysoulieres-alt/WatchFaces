package com.ysoulieres.watchfaceshub

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.util.Log
import androidx.wear.watchfacepush.WatchFacePushManagerFactory
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import java.io.File

/**
 * Updates the bundled default watch face whenever the Wear bridge app itself
 * is upgraded and bundles a newer default_watchface.apk.
 */
class PackageReplacedReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        if (intent.action != Intent.ACTION_MY_PACKAGE_REPLACED) return
        val pending = goAsync()
        CoroutineScope(Dispatchers.IO).launch {
            val tmpFile = File(context.cacheDir, "default_watchface_update.apk")
            try {
                val defaultPkg = context.getString(R.string.default_wf_pkg)
                val defaultName = context.getString(R.string.default_wf_name)
                val defaultToken = context.getString(R.string.default_wf_token)
                val defaultVer = context.resources.getInteger(R.integer.default_wf_version_code)

                val manager = WatchFacePushManagerFactory.createWatchFacePushManager(context)
                val existing = manager.listWatchFaces().installedWatchFaceDetails
                    .firstOrNull { it.packageName == defaultPkg } ?: return@launch

                if (existing.versionCode >= defaultVer.toLong()) return@launch

                context.assets.open("default_watchface.apk").use { input ->
                    tmpFile.outputStream().buffered().use { output -> input.copyTo(output) }
                }
                WatchFacePushService.installWatchFace(
                    context = context,
                    apkFile = tmpFile,
                    token = defaultToken,
                    displayName = defaultName,
                    packageName = defaultPkg,
                    versionCode = defaultVer,
                    versionName = "bundled",
                )
            } catch (e: Exception) {
                Log.w("PackageReplacedReceiver", "Skipped default watch face update", e)
            } finally {
                tmpFile.delete()
                pending.finish()
            }
        }
    }
}
