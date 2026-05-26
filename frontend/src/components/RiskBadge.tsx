interface Props {
  risk: string | null
}

export function RiskBadge({ risk }: Props) {
  if (risk === 'HIGH') {
    return (
      <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-red-100 text-red-600">
        HIGH
      </span>
    )
  }
  return (
    <span className="inline-flex items-center px-2 py-0.5 rounded text-xs font-medium bg-gray-100 text-gray-500">
      NORMAL
    </span>
  )
}
