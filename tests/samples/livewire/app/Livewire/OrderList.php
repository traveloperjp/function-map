<?php

namespace App\Livewire;

use Livewire\Component;

class OrderList extends Component
{
    public string $search = '';

    public function updatedSearch(): void
    {
        $this->resetSelection();
    }

    public function remove(int $id): void
    {
        $this->resetSelection();
        $this->dispatch('order-removed', id: $id);
    }

    private function resetSelection(): void
    {
        $this->reset('selected');
    }

    public function render()
    {
        return view('livewire.order-list');
    }
}
