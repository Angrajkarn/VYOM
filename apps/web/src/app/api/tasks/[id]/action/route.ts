import { NextRequest, NextResponse } from 'next/server'

const BACKEND_URL = process.env.VYOM_BACKEND_URL || 'http://localhost:8080'

export async function POST(
  request: NextRequest,
  { params }: { params: { id: string; action: string } }
) {
  try {
    const authHeader = request.headers.get('Authorization') || ''

    const response = await fetch(`${BACKEND_URL}/api/tasks/${params.id}/${params.action}`, {
      method: 'POST',
      headers: {
        'Authorization': authHeader,
      },
    })

    if (!response.ok) {
      const error = await response.text()
      return NextResponse.json({ error: error || 'Action failed' }, { status: response.status })
    }

    const data = await response.json()
    return NextResponse.json(data)
  } catch (error) {
    console.error('Task action error:', error)
    return NextResponse.json({ error: 'Internal server error' }, { status: 500 })
  }
}