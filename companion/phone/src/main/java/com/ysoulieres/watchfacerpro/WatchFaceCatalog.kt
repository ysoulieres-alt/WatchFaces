package com.ysoulieres.watchfacerpro

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import org.json.JSONObject

data class WatchFaceItem(
    val slug: String,
    val displayName: String,
    val category: String,
    val packageName: String,
    val versionCode: Int,
    val versionName: String,
    val minSdkVersion: Int,
    val wffVersion: Int,
    val apkAsset: String,
    val previewAsset: String,
    val sizeBytes: Long,
    val sha256: String,
    val validationToken: String,
    val isPaid: Boolean,
    val productId: String,
    val suggestedPrice: String,
    val isDefaultWearFace: Boolean,
    val description: String,
    val features: List<String>,
)

object WatchFaceCatalog {
    fun load(context: Context): List<WatchFaceItem> {
        val raw = context.assets.open("catalog/catalog.json").bufferedReader().use { it.readText() }
        val root = JSONObject(raw)
        val arr = root.getJSONArray("faces")
        return List(arr.length()) { index ->
            val obj = arr.getJSONObject(index)
            val featuresArr = obj.optJSONArray("features")
            val features = if (featuresArr != null) {
                List(featuresArr.length()) { i -> featuresArr.optString(i) }.filter { it.isNotBlank() }
            } else {
                emptyList()
            }
            WatchFaceItem(
                slug = obj.getString("slug"),
                displayName = obj.getString("displayName"),
                category = obj.optString("category", "Watch Face"),
                packageName = obj.getString("packageName"),
                versionCode = obj.getInt("versionCode"),
                versionName = obj.getString("versionName"),
                minSdkVersion = obj.getInt("minSdkVersion"),
                wffVersion = obj.getInt("wffVersion"),
                apkAsset = obj.getString("apkAsset"),
                previewAsset = obj.optString("previewAsset", ""),
                sizeBytes = obj.getLong("sizeBytes"),
                sha256 = obj.getString("sha256"),
                validationToken = obj.getString("validationToken"),
                isPaid = obj.optBoolean("isPaid", false),
                productId = obj.optString("productId", ""),
                suggestedPrice = obj.optString("suggestedPrice", "Free"),
                isDefaultWearFace = obj.optBoolean("isDefaultWearFace", false),
                description = obj.optString("description", ""),
                features = features,
            )
        }
    }

    fun loadPreview(context: Context, assetPath: String): Bitmap? {
        if (assetPath.isBlank()) return null
        return runCatching {
            context.assets.open(assetPath).use { BitmapFactory.decodeStream(it) }
        }.getOrNull()
    }
}
