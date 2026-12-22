<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

class OrderItem extends Model
{
    public function calculateSubtotal(): int
    {
        return $this->price * $this->quantity;
    }
}
