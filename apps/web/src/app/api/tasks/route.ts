import { NextRequest, NextResponse } from 'next/server'

const BACKEND_URL = process.env.VYOM_BACKEND_URL || 'http://localhost:8080'

export async function GET(request: NextRequest) {
  try {
    const authHeader = request.headers.get('Authorization') || ''

    const response = await fetch(`${BACKEND_URL}/api/tasks`, {
      headers: {
        'Authorization': authHeader,
      },
    })

    if (!response.ok) {
      return NextResponse.json({ error: 'Failed to fetch tasks' }, { status: response.status })
    }

    const data = await response.json()
    return NextResponse.json(data)
  } catch (error) {
    console.error('Tasks GET error:', error)
    return NextResponse.json({ error: 'Internal server error' }, { status: 500 })
  }
}

export async function POST(request: NextRequest) {
  try {
    const body = await request.json()
    const authHeader = request.headers.get('Authorization') || ''

    const response = await fetch(`${BACKEND_URL}/api/tasks`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': authHeader,
      },
      body: JSON.stringify(body),
    })

    if (!response.ok) {
      const error = await response.text()
      return NextResponse.json({ error: error || 'Failed to create task' }, { status: response.status })
    }

    const data = await response.json()
    return NextResponse.json(data)
  } catch (error) {
    console.error('Tasks POST error:', error)
    return NextResponse.json({ error: 'Internal server error' }, { status: 500 })
  }
}