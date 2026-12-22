<?php

namespace Shop\Support;

if (!function_exists('Shop\Support\format_price')) {
    function format_price(int $price): string
    {
        return number_format($price) . '円';
    }
}

function write_log(string $text): void
{
    echo $text; ?>
<p>関数の外のHTML { </p>
<?php }
