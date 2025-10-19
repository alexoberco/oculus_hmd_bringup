from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, SetEnvironmentVariable, TimerAction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory
import os

def generate_launch_description():
    # Paquetes y rutas
    bringup_share = get_package_share_directory('oculus_hmd_bringup')
    sim_share = get_package_share_directory('oculus_hmd_sim')
    ros_pkg_share = get_package_share_directory('rosPackage')   # donde está tu URDF
    moveit_share = get_package_share_directory('pepper_moveit_config')

    urdf_path  = os.path.join(ros_pkg_share, 'urdf', 'peperURDF.urdf')
    world_path = os.path.join(sim_share, 'worlds', 'hmd_world.sdf')
    bridge_yaml = os.path.join(sim_share, 'config', 'bridge.yaml')
    img_yaml    = os.path.join(sim_share, 'config', 'bridge_image.yaml')
    rviz_cfg    = os.path.join(sim_share, 'config', 'rviz_config.rviz')
    servo_yaml  = os.path.join(bringup_share, 'config', 'pepper_servo.yaml')  # opcional

    # 1) Donde están las mallas y SDF/URDF para Gazebo
    set_gz_res = SetEnvironmentVariable(
        name='GZ_SIM_RESOURCE_PATH',
        value=os.path.dirname(ros_pkg_share) + os.pathsep + os.environ.get('GZ_SIM_RESOURCE_PATH', '')
    )

    # 2) Gazebo Harmonic con tu mundo
    gz = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('ros_gz_sim'), 'launch', 'gz_sim.launch.py')),
        launch_arguments={'gz_args': f'-r {world_path}'}.items()
    )

    # 3) Publica robot_description (útil para TF/RViz/MoveIt)
    robot_state_pub = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        parameters=[{'robot_description': open(urdf_path).read()},
                    {'use_sim_time': True}],
        output='screen'
    )

    # 4) Spawn del modelo URDF en el mundo
    spawn = Node(
        package='ros_gz_sim',
        executable='create',
        output='screen',
        arguments=['-world', 'hmd_world',
                   '-file', urdf_path,
                   '-name', 'hmd_head',
                   '-x', '0', '-y', '0', '-z', '0.12']
    )

    # 5) Bridges (clock, joint_states, cámara, etc.)
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='parameter_bridge',
        parameters=[{'config_file': bridge_yaml}],
        output='screen'
    )

    gz_image_bridge = Node(
        package='ros_gz_image',
        executable='image_bridge',
        name='ros_gz_image_bridge',
        arguments=['/hmd_cam/image'],
        parameters=[img_yaml],
        output='screen'
    )

    # 6) MoveIt (launch generado por el MSA)
    moveit_demo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(os.path.join(moveit_share, 'launch', 'demo.launch.py'))
    )

    # 7) Spawners de ros2_control (espera un poco a que Gazebo cree /controller_manager)
    spawner_js = Node(
        package='controller_manager', executable='spawner', output='screen',
        arguments=['joint_state_broadcaster', '--controller-manager', '/controller_manager',
                   '--controller-manager-timeout', '30']
    )
    spawner_left = Node(
        package='controller_manager', executable='spawner', output='screen',
        arguments=['left_arm_controller', '--controller-manager', '/controller_manager',
                   '--controller-manager-timeout', '30']
    )
    spawner_right = Node(
        package='controller_manager', executable='spawner', output='screen',
        arguments=['right_arm_controller', '--controller-manager', '/controller_manager',
                   '--controller-manager-timeout', '30']
    )

    # 8) RViz2 (si no lo abre el launch de MoveIt)
    rviz = Node(
        package='rviz2', executable='rviz2', name='rviz2',
        arguments=['-d', rviz_cfg],
        parameters=[{'use_sim_time': True}],
        output='screen'
    )

    # 9) (Opcional) MoveIt Servo
    servo = Node(
        package='moveit_servo', executable='servo_node', name='moveit_servo',
        parameters=[servo_yaml],
        output='screen',
        condition=None  # activa quitando/poniendo este nodo o usando un LaunchArgument
    )

    # Timer para dar tiempo a que arranque Gazebo y el plugin gz_ros2_control
    delayed_spawners = TimerAction(period=5.0, actions=[spawner_js, spawner_left, spawner_right])

    return LaunchDescription([
        set_gz_res,
        gz,
        spawn,
        bridge,
        gz_image_bridge,
        robot_state_pub,
        moveit_demo,
        delayed_spawners,
        rviz,
        # servo,  # <- descomenta si quieres Servo siempre
    ])
