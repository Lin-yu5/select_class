<?php

test('the application returns a successful response', function () {
    $response = $this->get('/');

    $response->assertStatus(200);
});

test('manual submission rejects student_id longer than 9 characters', function () {
    $response = $this->post('/cpas/manual', [
        'student_id' => 's1234567890',
        'scores' => array_fill(0, 12, 5),
    ]);

    $response->assertSessionHasErrors('student_id');
});
