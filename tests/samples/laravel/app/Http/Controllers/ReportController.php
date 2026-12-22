<?php

namespace App\Http\Controllers;

use App\Jobs\BuildReport;

class ReportController extends Controller
{
    public function __invoke()
    {
        BuildReport::dispatch(now());

        return back();
    }
}
