import { NextRequest, NextResponse } from 'next/server'

export async function POST(request: NextRequest) {
  try {
    const body = await request.json()
    const { goal, source, mode, priority, runs, interval, retention } = body

    if (!goal || typeof goal !== 'string') {
      return NextResponse.json({ error: 'Goal is required' }, { status: 400 })
    }

    // Forward to VYOM backend
    const backendUrl = process.env.VYOM_BACKEND_URL || 'http://localhost:8080'
    const response = await fetch(`${backendUrl}/api/plan`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': request.headers.get('Authorization') || '',
      },
      body: JSON.stringify({
        goal,
        source: source || '',
        mode: mode || 'balanced',
        priority: priority || 0,
        runs: runs || 1,
        interval: interval || 60,
        retention: retention || 0,
      }),
    })

    if (!response.ok) {
      const error = await response.text()
      return NextResponse.json({ error: error || 'Failed to create plan' }, { status: response.status })
    }

    const plan = await response.json()
    return NextResponse.json(plan)
  } catch (error) {
    console.error('Plan API error:', error)
    return NextResponse.json({ error: 'Internal server error' }, { status: 500 })
  }
}