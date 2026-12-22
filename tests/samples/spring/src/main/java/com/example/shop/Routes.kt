package com.example.shop

import io.ktor.server.application.*
import io.ktor.server.response.*
import io.ktor.server.routing.*

fun Application.configureRoutes() {
    routing {
        get("/health") { call.respondText(describeHealth()) }
        route("/items") {
            get { call.respond(loadItems()) }
            get("/{id}") { call.respond(findItem(call.parameters["id"])) }
        }
    }
}

private fun describeHealth() = "ok"
private fun loadItems() = listOf("本")
private fun findItem(id: String?) = loadItems().first { it == id }
