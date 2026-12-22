<?php

namespace App\Http\Controllers;

use Inertia\Inertia;

class OrderController
{
    public function index()
    {
        return view('orders');
    }

    public function show(int $id)
    {
        return Inertia::render('Orders/Show', ['order' => $this->loadOrder($id)]);
    }

    private function loadOrder(int $id): array
    {
        return ['id' => $id];
    }
}
