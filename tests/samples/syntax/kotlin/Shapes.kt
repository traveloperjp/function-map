@file:Suppress("unused")

package syntax

import kotlin.math.PI
import kotlin.properties.Delegates

typealias Listener<T> = (T) -> Unit

sealed interface Shape {
    val area: Double
    fun scale(by: Double): Shape

    data class Circle(val radius: Double) : Shape {
        override val area get() = PI * radius.squared()
        override fun scale(by: Double) = copy(radius = radius * by)
    }

    data class Box(val width: Double, val height: Double = width) : Shape {
        constructor(side: Int) : this(side.toDouble()) {
            log("box")
        }

        override val area: Double by lazy { width * height }
        override fun scale(by: Double): Shape = Box(width * by, height * by)
    }

    data object Empty : Shape {
        override val area = 0.0
        override fun scale(by: Double) = this
    }
}

private fun Double.squared() = this * this

internal inline fun <reified T : Shape> List<Shape>.pick(crossinline accept: (T) -> Boolean = { true }): List<T> =
    filterIsInstance<T>().filter { accept(it) }

fun log(text: String, vararg extras: Any?) {
    println("""$text { ${extras.joinToString { "<${it}>" }} """)
}

class Canvas<S : Shape>(private val listener: Listener<S>? = null) {
    private val shapes = mutableListOf<S>()
    var count: Int by Delegates.observable(0) { _, old, new -> report(old, new) }
        private set

    operator fun plusAssign(shape: S) {
        shapes += shape
        count++
        listener?.invoke(shape)
    }

    fun describe(shape: Shape): String = when (shape) {
        is Shape.Circle -> "円 ${shape.radius.squared()}"
        is Shape.Box if shape.width == shape.height -> "正方形"
        is Shape.Box -> buildString { append(formatSize(shape.width)) }
        Shape.Empty -> "なし"
    }

    fun total(): Double {
        fun round(value: Double) = Math.round(value * 10) / 10.0
        return shapes.sumOf { round(it.area) }
    }

    fun largest(): Shape? = shapes.maxByOrNull(Shape::area)?.scale(2.0)

    private fun report(old: Int, new: Int) = log("$old → $new")

    private fun formatSize(size: Double): String {
        val label = if (size > 1) { "大" } else { "小" }
        return label
    }

    companion object Factory {
        @JvmStatic
        fun create(): Canvas<Shape> = Canvas<Shape> { shape -> log(shape.toString()) }.apply { log("作成") }
    }
}

fun main() {
    val canvas = Canvas.create()
    canvas += Shape.Circle(1.0)
    canvas.describe(Shape.Box(3))
    with(canvas) { total() }
    listOf<Shape>(Shape.Empty).pick<Shape.Circle> { it.area > 0 }
    canvas.let(::draw)
}

private fun draw(canvas: Canvas<Shape>) = canvas.largest()
